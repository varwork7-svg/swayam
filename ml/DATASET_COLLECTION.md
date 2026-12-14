# SWAYAM Dataset Collection and Preparation Manual

This manual provides complete instructions for human curators and developers manually assembling the 4-class incident image dataset for the SWAYAM incident classification model.

---

## 1. Target Scope and Volume

* **Target Volume per Class**: **300 to 500 images** per class.
* **Total Initial Dataset Size**: **1,200 to 2,000 images** across all 4 classes.
* **Class Balance**: Strict parity across all four classes (~1:1:1:1 ratio) to ensure the classifier does not develop a prior frequency bias toward any single incident category.

```text
ml/data/raw/
├── fire/             (~300–500 images)
├── road_accident/    (~300–500 images)
├── flood/            (~300–500 images)
└── other/            (~300–500 images)
```

---

## 2. Four Class Definitions & Inclusion / Exclusion Criteria

### 1. Fire (`fire`)
* **What to Collect (Inclusions)**:
  * Structural fires (houses, multi-story buildings, commercial warehouses, industrial plants).
  * Wildfires, forest fires, brushfires, and agricultural field fires.
  * Vehicle fires (automobiles, transit buses, trucks) actively engulfed in flames.
  * Massive combustion scenes with visible open fire and dense smoke plumes.
* **What NOT to Collect (Exclusions)**:
  * Domestic cooking fires, kitchen stoves, candles, and incense.
  * Household fireplaces, backyard barbecues, or regulated campfires.
  * Sunsets, sunrises, or reddish twilight clouds that mimic orange hues.
  * Clean factory steam, HVAC exhaust, or ordinary chimney smoke.

### 2. Road Accident (`road_accident`)
* **What to Collect (Inclusions)**:
  * Multi-vehicle and single-vehicle collisions (cars, trucks, motorcycles, buses).
  * Overturned, rolled-over, or crushed vehicles on roads, highways, or shoulders.
  * Vehicles crashed into barriers, guardrails, trees, utility poles, or buildings.
  * Identifiable accident wreckage scenes with debris, skid marks, or emergency halting.
* **What NOT to Collect (Exclusions)**:
  * Normal moving traffic or routine highway congestion.
  * Intact, undamaged vehicles parked on curbs, driveways, or parking structures.
  * Minor bumper scuffs, parking lot door dings, or paint blemishes.
  * Auto repair workshops, scrapyards, junkyards, or vehicle salvage facilities.
  * Toy, miniature, or CGI simulation vehicles.

### 3. Flood (`flood`)
* **What to Collect (Inclusions)**:
  * Roads, highways, and bridges submerged or impassable due to standing or rushing water.
  * Residential, urban, or commercial buildings partially submerged in floodwaters.
  * Stranded, stalled, or submerged vehicles in flooded streets.
  * Extensive riverbank overflows or dam breach inundation affecting surrounding land.
* **What NOT to Collect (Exclusions)**:
  * Natural rivers, lakes, beaches, ocean shorelines, or waterways under calm/normal flow.
  * Swimming pools, decorative public fountains, canals, or irrigation ditches.
  * Shallow sidewalk puddles after ordinary rain.
  * Rain-only photography (e.g. raindrops on window glass, dark rainy skies without floodwater).

### 4. Other (`other`)
* **What to Collect (Inclusions)**:
  * **Genuine emergency and disaster incidents** that do not belong to Fire, Road Accident, or Flood:
    * Structural building collapses and earthquake rubble / debris piles.
    * Landslides, mudslides, and heavy rockfalls obstructing roadways or destroying property.
    * Major fallen trees or massive branches blocking streets, crushing cars, or downing live power lines.
    * Road sinkholes, pavement cave-ins, and large ground fissures.
    * Industrial chemical spills, pipeline ruptures, or toxic gas emergency incidents.
* **What NOT to Collect (Exclusions)**:
  * **DO NOT populate this class with arbitrary everyday photos**:
    * No selfies, people portraits, or office interiors.
    * No domestic pets, wildlife, or zoo animals.
    * No food, beverages, dining, or kitchen scenes.
    * No memes, illustrations, diagrams, screenshots, or artwork.
    * No generic landscape, mountain, or vacation photography.
  * Any scene displaying active fire belongs in `fire`.
  * Any scene displaying submerged roadways belongs in `flood`.
  * Any scene displaying vehicle collisions belongs in `road_accident`.

---

## 3. Recommended Diversity and Quality Standards

To ensure the trained MobileNetV3-Small model generalizes well to real-world citizen uploads:

1. **Resolution & Dimensions**:
   * Minimum resolution: **$224 \times 224$ pixels** (the native input size of MobileNetV3).
   * Prefer images between $400 \times 400$ and $1920 \times 1080$ pixels.
   * Avoid thumbnail-sized or heavily pixelated images.
2. **Lighting & Time of Day**:
   * Collect a balanced mix of daytime, twilight, and nighttime scenes for each class.
3. **Weather & Atmosphere**:
   * Include clear daylight, overcast, rainy, hazy, and foggy conditions.
4. **Camera Angles & Perspectives**:
   * Citizen phone snapshots (eye-level, handheld).
   * Elevated / balcony / upper-floor viewpoints.
   * Vehicle dashcam angles.
   * Close-up wreckage shots and wide-angle whole-scene shots.
5. **Watermarks & Overlays**:
   * Reject images where large logos, timestamps, breaking news chyrons, or copyright banners obscure the emergency subject.

---

## 4. Source Tracking & Licensing

Every image added to `ml/data/raw/` should have its provenance documented in `ml/dataset_sources.csv` (see [`ml/dataset_sources.csv.example`](file:///d:/Projects/SWAYAM/ml/dataset_sources.csv.example)):

```csv
filename,class,source,license,source_url
building_fire_01.jpg,fire,Unsplash,Unsplash-License,https://unsplash.com/photos/xyz
highway_crash_01.jpg,road_accident,Wikimedia,CC-BY-SA-4.0,https://commons.wikimedia.org/...
```

* **Permissible Sources**: Open-licensed repositories (Wikimedia Commons, Unsplash, Pexels, Pixabay, open disaster research datasets, government emergency service portals).
* **Respect Licensing**: Record the license (CC0, CC-BY, Public Domain, etc.) for academic and production compliance.

---

## 5. Duplicate and Data Leakage Dangers

### Why Exact & Near Duplicates Matter:
* If identical or near-identical images exist in your training set, the model over-weights those specific scenes.
* If a duplicate exists across **train** and **test**, the evaluation metric is compromised: the model is tested on an image it already memorized, artificially inflating accuracy by 5–15%.

### Why Event-Level Burst Leakage is Dangerous:
* Emergency events are photographed in rapid bursts (e.g. 10 photos of the same burning chemical plant from slightly different angles).
* If 7 of those photos are placed in `train` and 3 in `test`, the model merely memorizes the distinctive chemical storage tank or building facade, not the abstract visual concept of *fire*.
* **Mitigation**:
  * Keep all photos from the same physical event grouped together.
  * Ensure all photos of an event belong to either `train`, `val`, or `test`—never split across them.

---

## 6. The 70 / 15 / 15 Dataset Split

The pipeline partitions each class into:
* **70% Training (`train`)**: Used for fine-tuning the model weights.
* **15% Validation (`val`)**: Used after each epoch to select the best checkpoint and tune hyperparameters without overfitting.
* **15% Test (`test`)**: Held out completely until training is finalized. Evaluated only once to produce true generalization metrics (confusion matrix, precision, recall, F1).

---

## 7. How to Run the Preparation Pipeline

Once raw images have been placed in `ml/data/raw/{fire, road_accident, flood, other}`:

### Step A: Inventory and Audit the Raw Images
```bash
python ml/scripts/inventory_dataset.py --data-dir ml/data/raw --sources-csv ml/dataset_sources.csv
```

### Step B: Execute Automated Preparation & Splitting
```bash
python ml/scripts/prepare_dataset.py --raw-dir ml/data/raw --output-dir ml/data/dataset --seed 42
```

### Step C: Audit the Resulting Split Dataset
```bash
python ml/scripts/validate_dataset.py --dataset-dir ml/data/dataset
```
