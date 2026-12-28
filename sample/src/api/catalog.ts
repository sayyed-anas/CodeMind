import { products } from '../db/products'

// List available products and their stock.
export function catalog() {
  return [...products.values()].filter(p => p.stock > 0)
}
