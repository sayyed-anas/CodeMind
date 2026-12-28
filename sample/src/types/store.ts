export type Item = { sku: string; quantity: number }
export type Receipt = { id: string; paid: boolean; total: number }
export type Order = { items: Item[]; receipt: Receipt; status: string }
