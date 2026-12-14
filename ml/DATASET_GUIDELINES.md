# SWAYAM Incident Classification Dataset Guidelines

This document outlines the visual criteria, category definitions, data collection rules, and quality control procedures for the SWAYAM 4-class emergency image classifier: **Fire**, **Road Accident**, **Flood**, and **Other**.

---

## 1. Target Categories & Classification Rules

The classifier is designed to assist emergency response dispatchers by prioritizing incident media. Images must have a clear primary emergency subject.

### Category 1: Fire (`fire`)

* **Visual Inclusions (What belongs)**:
  * Active structural and building fires (residential, commercial, industrial).
  * Wildfires, forest fires, bushfires, and vegetation fires.
  * Burning vehicles (cars, buses, trucks, motorcycles) with active flames.
  * Large open fires and explosions emitting heavy, dense combustion smoke and visible flame fronts.
* **Exclusions (What does NOT belong)**:
  * Domestic cooking fires, kitchen stoves, or gas burners.
  * Small decorative candles, incense, or holiday sparklers.
  * Domestic indoor fireplaces or regulated barbecue grills.
  * Sunsets, sunrises, or reddish/orange clouds without combustion.
  * Factory steam, clean exhaust fumes, or non-hazardous chimney smoke.

---

### Category 2: Road Accident (`road_accident`)

* **Visual Inclusions (What belongs)**:
  * Direct collisions between vehicles (cars, trucks, motorcycles, buses, bicycles).
  * Overturned, rolled-over, or crushed vehicles on roads, highways, or shoulders.
  * Vehicles crashed into guardrails, concrete dividers, utility poles, trees, or buildings.
  * Active accident wreckage scenes with emergency context (spilled debris, deployed airbags, traffic halts).
* **Exclusions (What does NOT belong)**:
  * Normal moving traffic or routine traffic congestion.
  * Intact, undamaged parked cars in parking lots or residential driveways.
  * Minor cosmetic scratches, small door dings, or normal wear-and-tear on parked vehicles.
  * Junkyards, vehicle scrap facilities, or auto repair shops lacking incident context.
  * Toy, miniature, or CGI model cars.

---

### Category 3: Flood (`flood`)

* **Visual Inclusions (What belongs)**:
  * Roads, highways, and bridges submerged under significant floodwater.
  * Residential or commercial streets and buildings inundated by overflowing rivers or flash floods.
  * Motor vehicles partially or fully submerged or stranded in floodwater.
  * Severe urban or rural waterlogging causing public disruption or evacuation.
* **Exclusions (What does NOT belong)**:
  * Natural water bodies under normal conditions (beaches, rivers, lakes, oceans, coastlines).
  * Swimming pools, ornamental fountains, canals, or ponds.
  * Minor shallow puddles on sidewalks after light rain.
  * Ordinary rainfall viewed through window panes or car windshields without street accumulation.

---

### Category 4: Other (`other`)

The `other` category is **NOT** a collection of random everyday photos. It represents **plausible emergencies, public hazards, and natural disasters** that do not fit the top three categories.

* **Visual Inclusions (What belongs)**:
  * Structural building collapses and earthquake rubble / debris fields.
  * Landslides, mudslides, and rockfalls blocking roads or engulfing structures.
  * Large fallen trees or heavy branches blocking thoroughfares or crushing powerlines.
  * Road sinkholes, pavement cave-ins, and severe ground fissures.
  * Industrial chemical spills, pipeline ruptures, or toxic gas emergency incidents.
* **Exclusions (What does NOT belong)**:
  * **DO NOT include random non-emergency photographs**:
    * No selfies, portraits, or human crowds.
    * No pets, domestic animals, or wildlife.
    * No food, dining, or indoor lifestyle photos.
    * No clean office interiors, furniture, or classroom desks.
    * No memes, illustrations, diagrams, or digital screenshots.
    * No generic landscape or travel photography without hazard.
  * Images showing active flames belong in `fire`.
  * Images showing submerged streets belong in `flood`.
  * Images showing traffic collisions belong in `road_accident`.

---

## 2. Dataset Quality and Diversity Guidelines

To train a robust MobileNetV3 model that generalizes to real emergency reports:

1. **Resolution & Aspect Ratio**:
   * Minimum resolution: **$224 \times 224$ pixels** (the native input size for MobileNetV3).
   * Images should have clear subject visibility. Avoid heavily compressed or extremely low-resolution thumbnails ($< 150\text{px}$).
2. **Lighting & Weather Variation**:
   * Include daytime, twilight, and nighttime scenes for each category.
   * Include varied weather: sunny, overcast, rainy, hazy, and foggy conditions.
3. **Perspective & Angles**:
   * Include multiple viewpoints: dashcam perspectives, pedestrian street-level photos, overhead/balcony viewpoints, and wide-angle scene shots.
4. **Watermarks & Overlays**:
   * Avoid images with intrusive, large watermarks, timestamps, channel logos, or news banners obscuring the central incident area.
5. **Class Ambiguity**:
   * Reject images where the subject is ambiguous (e.g. an overturned car that is also on fire should be categorized by its primary operational emergency, or excluded if classification would confuse the boundary).

---

## 3. Data Leakage and Deduplication Protocol

1. **Exact Duplicate Prevention**:
   * All images must be checked using SHA-256 cryptographic hashing. Exact duplicate files must be discarded immediately.
2. **Near-Duplicate Prevention**:
   * Near-duplicate images (e.g. identical images saved at different JPEG compression levels, cropped versions, or resized copies) must be filtered using perceptual hashing (`imagehash` pHash with Hamming distance threshold $\le 4$).
3. **Event-Level Burst Leakage Prevention**:
   * Emergency events typically generate bursts of photos from bystanders or journalists (e.g., 10 photos of the same vehicle crash from slightly different angles).
   * **Rule**: All photos originating from the same real-world incident event must reside entirely in **one single partition** (`train`, `val`, or `test`). Splitting photos of the same event across train and test causes artificial accuracy inflation (memorization of unique vehicle paint, building facades, or scenery).
   * When collecting datasets, maintain an incident/source identifier where available (e.g., in a metadata CSV).
