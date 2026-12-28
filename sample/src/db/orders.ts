import type { Item, Order, Receipt } from '../types/store'

const orders = new Map<string, Order>()

// Store a paid order in memory, keyed by receipt ID.
export function saveOrder(items: Item[], receipt: Receipt) {
  if (!receipt.paid) throw new Error('Unpaid order')
  const order = { items, receipt, status: 'confirmed' }
  orders.set(receipt.id, order)
  return order
}

export function findOrder(id: string) {
  return orders.get(id)
}
