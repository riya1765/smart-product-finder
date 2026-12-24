# Retrieval evaluation (k=5, 40 queries, 177 products)

## all (40 queries)

| method | Hit@5 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|
| keyword | 0.75 | 0.55 | 0.42 | 0.39 |
| semantic | 0.97 | 0.88 | 0.65 | 0.57 |
| hybrid | 1.00 | 0.89 | 0.64 | 0.55 |

## keyword-style (10 queries)

| method | Hit@5 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|
| keyword | 1.00 | 1.00 | 0.73 | 0.62 |
| semantic | 1.00 | 1.00 | 0.73 | 0.62 |
| hybrid | 1.00 | 1.00 | 0.73 | 0.62 |

## natural-language (30 queries)

| method | Hit@5 | MRR | nDCG@5 | P@5 |
|---|---|---|---|---|
| keyword | 0.67 | 0.40 | 0.31 | 0.31 |
| semantic | 0.97 | 0.84 | 0.63 | 0.56 |
| hybrid | 1.00 | 0.85 | 0.61 | 0.53 |

## Average latency per query (ms, this machine)

| method | ms |
|---|---|
| keyword | 7.0 |
| semantic | 5.9 |
| hybrid | 6.7 |

## Examples where keyword lookup missed but semantic search found it

- "something to keep my coffee hot on the drive to work" -> Urbanest Vacuum Insulated Tumbler
- "music at the pool party, it might get splashed" -> Kairo Portable Bluetooth Speaker Lite
- "my bag is too heavy at the airport check-in" -> Roamly Digital Luggage Scale Lite
- "sleeping on long bus journeys" -> Roamly Travel Neck Pillow Lite
- "my plants die when I go on vacation" -> Casa Nova Self-Watering Planter Max
- "record my mountain biking rides" -> Kairo 4K Action Camera
- "carry hot home food to the office" -> Urbanest Insulated Lunch Box Lite
- "learn coding from scratch" -> Pageturn Press Python Crash Course Book Max
- "stop sitting the whole day at my job" -> Sitwell Ergonomic Office Chair Plus
- "gift for a 7 year old who likes making things" -> Brickly Building Blocks Set Lite

## Queries semantic search still misses (top 5)

- "see where I am walking at night on a hike, hands free" wanted ['headlamp'], got ['Trailblaze Waterproof Trekking Shoes Plus', 'Trailblaze Waterproof Trekking Shoes Neo', 'Fitora Waterproof Trekking Shoes']
