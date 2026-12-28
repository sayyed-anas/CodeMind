import test from 'node:test'
import assert from 'node:assert/strict'
import { checkout, findOrder } from '../src/index'

test('checkout stores a paid order', async () => {
  const order = await checkout([{ sku: 'P01', quantity: 2 }], 'demo-approved')
  assert.equal(order.receipt.total, 900)
  assert.equal(findOrder(order.receipt.id), order)
})

test('declined payments reject checkout', async () => {
  await assert.rejects(checkout([{ sku: 'P02', quantity: 1 }], 'declined'), /declined/)
})
