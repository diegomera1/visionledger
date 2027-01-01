export const kinds = ['carton', 'tote', 'drum'] as const
export const marks = ['pending', 'confirmed', 'flagged'] as const
export const labels = { carton: 'Carton', tote: 'Tote', drum: 'Drum' } as const
export const statuses = { pending: 'Unreviewed', confirmed: 'Confirmed', flagged: 'Flagged' } as const
