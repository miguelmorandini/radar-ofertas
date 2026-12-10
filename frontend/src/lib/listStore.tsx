"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

export interface SavedBasketItem {
  product_id: number;
  canonical_name: string;
  display_unit: string;
  quantity: number;
}

interface ListContextValue {
  items: SavedBasketItem[];
  totalCount: number;
  addItem: (item: Omit<SavedBasketItem, "quantity">) => void;
  updateQuantity: (productId: number, quantity: number) => void;
  removeItem: (productId: number) => void;
  clearList: () => void;
}

const STORAGE_KEY = "radar_ofertas_shopping_list_v1";

const ListContext = createContext<ListContextValue | undefined>(undefined);

export function ListProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<SavedBasketItem[]>([]);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (!active) return;
      try {
        const raw = localStorage.getItem(STORAGE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw) as SavedBasketItem[];
          if (Array.isArray(parsed)) setItems(parsed);
        }
      } catch {
        // ignore storage errors
      } finally {
        setHydrated(true);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
    } catch {
      // ignore storage errors
    }
  }, [items, hydrated]);

  const addItem = (item: Omit<SavedBasketItem, "quantity">) => {
    setItems((prev) => {
      const existing = prev.find((i) => i.product_id === item.product_id);
      if (existing) {
        return prev.map((i) =>
          i.product_id === item.product_id ? { ...i, quantity: i.quantity + 1 } : i
        );
      }
      return [...prev, { ...item, quantity: 1 }];
    });
  };

  const updateQuantity = (productId: number, quantity: number) => {
    if (quantity <= 0) {
      removeItem(productId);
      return;
    }
    setItems((prev) =>
      prev.map((i) => (i.product_id === productId ? { ...i, quantity } : i))
    );
  };

  const removeItem = (productId: number) => {
    setItems((prev) => prev.filter((i) => i.product_id !== productId));
  };

  const clearList = () => setItems([]);

  const totalCount = items.reduce((acc, item) => acc + item.quantity, 0);

  return (
    <ListContext.Provider
      value={{ items, totalCount, addItem, updateQuantity, removeItem, clearList }}
    >
      {children}
    </ListContext.Provider>
  );
}

export function useShoppingList(): ListContextValue {
  const ctx = useContext(ListContext);
  if (!ctx) {
    throw new Error("useShoppingList must be used inside ListProvider");
  }
  return ctx;
}
