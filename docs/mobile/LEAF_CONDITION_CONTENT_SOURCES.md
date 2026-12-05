# Leaf condition guide — content sources

The Leaf tab teaches field observation for the three fixed classifier labels:
**Healthy**, **Spotting**, **Powdery Mildew**. It does not diagnose, does not name a treatment, and
does not set severity thresholds. The app copy is limited to what the sources below support plus
generic plant-observation practice.

## Sources

1. **DOST-PCAARRD — "Tamarind production and fruit quality improved through S&T-based strategies"**
   https://www.pcaarrd.dost.gov.ph/index.php/quick-information-dispatch-qid-articles/tamarind-production-and-fruit-quality-improved-through-s-t-based-strategies
   Accessed 2026-11-23. Reports PSAU (Magalang, Pampanga) work on tamarind and names black leaf spot,
   powdery mildew, Fusarium leaf spot and Colletotrichum leaf spot among diseases managed in the
   project. Supports: these conditions occur on tamarind in the project's own field region, and
   management involves local expertise. Not used for treatment recommendations.

2. **Recoletos Multidisciplinary Research Journal 11(1), June 2023 — "Bio-efficacy of Trichoderma
   harzianum Rifai and Botanical Extracts against Major Fungal Pathogens of Tamarind (Tamarindus
   indica L.) under Field Condition"**
   https://rmrj.usjr.edu.ph/rmrj/index.php/RMRJ/article/download/1413/278
   Accessed 2026-11-23. Cites Gatan (2021) identifying Colletotrichum leaf spot, Cercospora leaf
   spot, black leaf spot and powdery mildew (Podosphaera sp.) as major tamarind leaf diseases in
   Central Luzon. Supports: multiple fungi produce leaf spots, so "Spotting" is a symptom label, not
   a pathogen; powdery mildew is associated with a Podosphaera species. Not used for dosage,
   fungicide choice or severity classes.

3. **In-app classifier contract** — `android/app/src/main/assets/leaf_model/manifest.json`
   Class order Healthy / Spotting / Powdery Mildew, architecture `dinov2_vits14`. The guide mirrors
   exactly these labels and states that an assessment is an indicator, not a diagnosis.

## Deliberate omissions

- No pathogen is asserted from a photo, filename or background.
- No treatment, fungicide, dosage or "cure" is recommended.
- No severity percentage or economic threshold is stated.
- No claim that a healthy-looking leaf means a healthy tree.
- Sources do not establish a single cause for every spot, so Spotting describes possible causes only
  and recommends local confirmation.
