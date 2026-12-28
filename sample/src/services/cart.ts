import type { Item } from '../types/store'
import { products } from '../db/products'

// Reject empty carts, invalid quantities and unavailable products.
export function validateCart(items: Item[]) {
  if (!items.length) throw new Error('Empty cart')
  return items.reduce((total, item) => {
    const product = products.get(item.sku)
    if (!product || !Number.isInteger(item.quantity) ||
        item.quantity < 1 || item.quantity > product.stock) {
      throw new Error('Invalid cart item')
    }
    return total + product.price * item.quantity
  }, 0)
}
