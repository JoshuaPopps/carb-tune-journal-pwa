# Carb Tune Journal — How to Use

Free phone logbook for carbureted bikes. Every jet change goes in the book, with how the bike ran after — so you can always go back to a tune that worked. No account, works offline.

![Carb Tune Journal](screenshots/carb-tune-journal-pwa.png)

> **Before you start:** Know your carb model (S&S Super E, Keihin CV40, etc.) and have your manual or instruction sheet handy for the factory baseline.

## Step 1: Open and install

Open [joshuapopps.github.io/carb-tune-journal-pwa](https://joshuapopps.github.io/carb-tune-journal-pwa/) on your phone. Add to Home Screen to install (Android: menu → Add to Home Screen; iPhone: Share → Add to Home Screen).

![home / Journal tab empty state](screenshots/steps/carb-tune-journal-pwa-journal-empty.png)

## Step 2: Try the example data

Just looking? Go to the **Data** tab and tap **Load example data**. You get an example bike and carb to poke at. Wipe it later from Data.

![Data tab / Load example data](screenshots/steps/carb-tune-journal-pwa-data-load-example.png)

## Step 3: Add your bike and carb

In **Bikes & Carbs**, add your bike and carb. Enter the factory baseline and where it came from (manual or instruction sheet).

> **⚠️ Warning:** It won't save without a source. That's on purpose — a baseline with no source is just a guess.

![Add bike/carb form](screenshots/steps/carb-tune-journal-pwa-add-bike-carb.png)

## Step 4: See your current setup

Open the **Journal** tab. Every line is marked **STOCK** or **≠ stock**, so you always know how far you've drifted from factory.

![Journal STOCK vs ≠ stock](screenshots/steps/carb-tune-journal-pwa-stock-vs-not-stock.png)

## Step 5: Log every change

Changed something? Log it. Only fill in what you touched — jet, needle, mixture screw, float — plus:

- Weather
- How it ran: idle, off idle, cruise, wide open
- What the plugs looked like

![new journal entry form](screenshots/steps/carb-tune-journal-pwa-new-entry-form.png)

> **💡 Tip:** One change at a time. Log it before the test ride, fill in how it ran after.

## Step 6: Check history

History shows exactly what changed between entries, like `Main jet 185 -> 190`. Bad tune? The book shows you how to go back.

![history delta view](screenshots/steps/carb-tune-journal-pwa-history-delta.png)

## Step 7: Jetting wizard and reference

Tuning from scratch? Use the **Jetting wizard** — it walks the manufacturer's order step by step (intermediate jet first, main jet last) for S&S Super E, Keihin CV40, or generic.

- **CV40 Ref** tab: deep reference
- **Checklists**: fuel-leak diagnosis and clone-carb bench checks

![Jetting wizard step](screenshots/steps/carb-tune-journal-pwa-jetting-wizard.png)

## Step 8: Back up

From the **Data** tab, export the whole journal as one JSON file. Import it back on a new phone.

## FAQ / Troubleshooting

**Where is my journal stored?**
On your device only. Export a backup now and then.

**I lost my phone — is my journal gone?**
Only if you never exported. Keep a JSON backup somewhere safe.

**Why won't it save my carb?**
You need a baseline source (manual/instruction sheet). Add it and save again.

## Related

- [Open Carb Tune Journal](https://joshuapopps.github.io/carb-tune-journal-pwa/)
- [GitHub repo](https://github.com/JoshuaPopps/carb-tune-journal-pwa)
- [Evo Diagnostic](https://github.com/JoshuaPopps/evo-diagnostic/blob/main/docs/WALKTHROUGH.md) · [Library Reader](https://github.com/JoshuaPopps/library-reader-pwa/blob/main/docs/WALKTHROUGH.md)
