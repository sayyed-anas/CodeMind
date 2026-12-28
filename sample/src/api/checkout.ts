import { validateCart } from '../services/cart'
import { processPayment } from '../services/payment'
import { saveOrder } from '../db/orders'
import type { Item } from '../types/store'

// Validate the cart before charging the customer and saving the order.
export async function checkout(items: Item[], paymentToken: string) {
  const total = validateCart(items)
  const receipt = await processPayment(paymentToken, total)
  return saveOrder(items, receipt)
}
