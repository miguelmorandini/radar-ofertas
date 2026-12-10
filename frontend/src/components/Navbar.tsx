"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ShoppingBasket, ShieldCheck, Store, TrendingDown } from "lucide-react";
import { useShoppingList } from "@/lib/listStore";

export function Navbar() {
  const pathname = usePathname();
  const { totalCount } = useShoppingList();

  return (
    <header className="site-header">
      <div className="container nav-inner">
        <Link href="/" className="brand-link">
          <span className="brand-mark" aria-hidden="true">
            <Store size={19} />
          </span>
          <span>Radar de Ofertas</span>
        </Link>

        <nav className="nav-links" aria-label="Navegação principal">
          <Link href="/" className={`nav-link ${pathname === "/" ? "active" : ""}`}>
            <TrendingDown size={16} />
            <span>Ofertas</span>
          </Link>

          <Link href="/lista" className={`nav-link ${pathname === "/lista" ? "active" : ""}`}>
            <ShoppingBasket size={16} />
            <span>Minha Lista</span>
            {totalCount > 0 && <span className="nav-badge mono-num">{totalCount}</span>}
          </Link>

          <Link href="/admin" className={`nav-link ${pathname.startsWith("/admin") ? "active" : ""}`}>
            <ShieldCheck size={16} />
            <span>Admin</span>
          </Link>
        </nav>
      </div>
    </header>
  );
}
