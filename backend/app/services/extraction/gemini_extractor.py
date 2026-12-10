import time
from datetime import date

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.core.config import get_settings
from app.schemas.extraction import FlyerBatchExtraction

EXTRACTION_SYSTEM_PROMPT = """
Você é um especialista em extração de dados de tabloides/panfletos de supermercados brasileiros.
Você receberá uma ou mais imagens que compõem um mesmo post/carrossel de ofertas.

REGRAS CRÍTICAS DE EXTRAÇÃO:
1. Classifique `is_flyer = false` se as imagens forem apenas avisos institucionais, feriados, sorteios ou vagas de emprego sem produtos e preços.
2. Contexto de carrossel: O nome do supermercado (`supermarket_name`) e a validade geral (`flyer_valid_from`, `flyer_valid_until`) muitas vezes aparecem apenas na página 1 ou no rodapé da última página. Propague esse contexto para o post inteiro.
3. Validades por seção/item: Se uma seção da mesma página tiver outra validade (ex: "Quinta e Sexta 10/12 e 11/12" vs "10/12 a 13/12") ou um item específico (ex: "SEXTA 11/12/2026"), preencha `valid_from`/`valid_until` no próprio item.
4. Preço DE/POR vs Preço de Clube/Cartão/App:
   - Se mostrar "DE R$ 6,49 / POR R$ 4,49", `original_price = 6.49`, `regular_price = 4.49` e `conditional_price = null` (pois o preço vale para qualquer cliente).
   - Se mostrar dois preços ativos (ex: amarelo normal R$ 49,90 e outro no "Cartão da Loja" / "No seu App" R$ 45,90), `regular_price = 49.90`, `conditional_price = 45.90`, `condition_type = "club"`.
   - NUNCA confunda parcelamento de bazar (ex: "6x R$ 17,49 no cartão") com preço condicional! Ignore o valor da parcela e registre apenas `regular_price = 104.94`.
5. Packs e Combos por quantidade:
   - Se mostrar "Pack c/ 12 Unidades R$ 35,88 | Nesta embalagem a unidade sai por R$ 2,99": `pack_count = 12`, `regular_price = 35.88`, `regular_price_is_pack_total = true`.
   - Se mostrar "R$ 2,49 un | Na compra de 5 unidades: R$ 10,00": `regular_price = 2.49`, `conditional_price = 10.00`, `condition_type = "combo"`, `condition_min_qty = 5`, `conditional_price_is_bundle_total = true`.
6. Células agrupadas (especialmente Hortifruti):
   - Se um único bloco de preço (ex: R$ 1,99) listar vários produtos como "Alho Cada 100g, Laranja Pera Rio, Melancia kg", DESDOBRE em ofertas separadas (uma para Alho 100g, uma para Laranja Pera Rio kg, uma para Melancia kg).
7. Unidades e pesos:
   - Extraia peso/volume por unidade individual (`package_quantity` + `package_unit` em `g`, `kg`, `ml`, `l`, `un`, `dz`, `m`). Ex: "cada 100g" -> `package_quantity = 100, package_unit = "g"`. "Kit c/ 6 un 500ml cada" -> `pack_count = 6, package_quantity = 500, package_unit = "ml"`.
8. Confiança:
   - Se a imagem estiver borrada/ilegível em algum peso ou preço, reduza `confidence` (< 0.75) e explique em `needs_review_reason`.
9. Recorte visual (bbox):
   - Para cada oferta, informe as coordenadas normalizadas de 0 a 1000 (`bbox_ymin`, `bbox_xmin`, `bbox_ymax`, `bbox_xmax`) do retângulo que engloba a foto + nome + preço daquele produto específico na página.
""".strip()


class GeminiFlyerExtractor:
    """Extracts structured offers from flyer image carousels using Gemini Vision."""

    def __init__(self, api_key: str | None = None, model_name: str | None = None) -> None:
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model_name = model_name or settings.GEMINI_VISION_MODEL
        self.embedding_model = settings.GEMINI_EMBEDDING_MODEL

    def _get_client(self) -> genai.Client:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY não configurada.")
        return genai.Client(api_key=self.api_key)

    def extract_flyer_batch(
        self,
        pages: list[tuple[int, bytes, str]],
        supermarket_hint: str | None = None,
        caption: str | None = None,
        reference_date: date | None = None,
    ) -> FlyerBatchExtraction:
        client = self._get_client()

        context_lines = [
            f"Data de referência do post: {(reference_date or date.today()).isoformat()}",
        ]
        if supermarket_hint:
            context_lines.append(f"Mercado esperado: {supermarket_hint}")
        if caption:
            context_lines.append(f"Legenda do post:\n{caption}")
        context_lines.append(
            "Extraia todos os produtos em oferta de todas as páginas na ordem em que aparecem."
        )

        contents: list[types.Part | str] = ["\n".join(context_lines)]
        for page_num, img_bytes, mime_type in pages:
            contents.append(f"--- Página {page_num} ---")
            contents.append(types.Part.from_bytes(data=img_bytes, mime_type=mime_type))

        models_to_try = [self.model_name]
        for fallback in ("gemini-3.5-flash-lite", "gemini-3.6-flash"):
            if fallback not in models_to_try:
                models_to_try.append(fallback)

        last_exc: Exception | None = None
        response = None
        for active_model in models_to_try:
            for attempt in range(3):
                try:
                    response = client.models.generate_content(
                        model=active_model,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            system_instruction=EXTRACTION_SYSTEM_PROMPT,
                            response_mime_type="application/json",
                            response_schema=FlyerBatchExtraction,
                            temperature=0.1,
                        ),
                    )
                    break
                except genai_errors.APIError as exc:
                    last_exc = exc
                    if exc.code == 404:
                        break
                    if exc.code in (429, 503):
                        if attempt < 2:
                            time.sleep(5 * (attempt + 1))
                            continue
                        break
                    raise
            if response is not None:
                break
        if response is None and last_exc is not None:
            raise last_exc
        assert response is not None
        if response.parsed is not None and isinstance(response.parsed, FlyerBatchExtraction):
            return response.parsed
        return FlyerBatchExtraction.model_validate_json(response.text or "{}")

    def embed_text(self, text: str) -> list[float] | None:
        if not self.api_key:
            return None
        client = self._get_client()
        result = client.models.embed_content(
            model=self.embedding_model,
            contents=text,
            config=types.EmbedContentConfig(output_dimensionality=768),
        )
        if result.embeddings:
            return list(result.embeddings[0].values)
        return None

    def embed_texts_batch(self, texts: list[str]) -> list[list[float] | None]:
        if not self.api_key or not texts:
            return [None for _ in texts]
        client = self._get_client()
        result = client.models.embed_content(
            model=self.embedding_model,
            contents=texts,
            config=types.EmbedContentConfig(output_dimensionality=768),
        )
        if not result.embeddings:
            return [None for _ in texts]
        return [list(emb.values) for emb in result.embeddings]
