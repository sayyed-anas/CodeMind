import type { Receipt } from '../types/store'

// Simulate a payment and return a receipt only for approved tokens.
export async function processPayment(token: string, total: number): Promise<Receipt> {
  if (token !== 'demo-approved') throw new Error('Payment declined')
  return { id: crypto.randomUUID(), total, paid: true }
}
