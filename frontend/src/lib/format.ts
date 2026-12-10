export function formatBRL(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  }).format(value);
}

export function formatDateBR(isoDate: string): string {
  const parts = isoDate.split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}`;
}

export function formatFullDateBR(isoDate: string): string {
  const parts = isoDate.split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

export const CATEGORY_LABELS: Record<string, string> = {
  all: "Todas",
  acougue: "Açougue",
  hortifruti: "Hortifruti",
  mercearia: "Mercearia",
  frios_laticinios: "Frios & Laticínios",
  bebidas: "Bebidas",
  limpeza: "Limpeza",
  higiene: "Higiene",
  padaria: "Padaria",
  bazar: "Bazar",
  pet: "Pet",
  outros: "Outros",
};

export function formatUnitPrice(value: number | null, basis: string | null): string | null {
  if (value === null || !basis) return null;
  const label = basis === "l" ? "L" : basis;
  return `${formatBRL(value)}/${label}`;
}
