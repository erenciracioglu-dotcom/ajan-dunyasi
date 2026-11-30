# Ajan Dünyası (Agent World) — an LLM Game of Life

A Conway-style grid world whose inhabitants are played by a **small local language model**. The rules are simple and enforced by code; the model only picks each agent's next move. Agents eat, starve, age, reproduce, keep a log of what they experienced, and can pass that log on to their offspring. The question: **how much complex behaviour comes out of simple rules when the players are LLMs that learn from experience?**

The default brain is **[Liquid AI d1-2B](https://huggingface.co/LiquidAI/d1-2B-GGUF)**, a 1.9B decision model built on **LFM3-VL-2B**. It answers a typed multiple-choice question in a single forward pass (no text generation) through llama.cpp's `/v1/systemone` endpoint, so one consumer GPU can drive a whole population: tens of thousands of decisions per run, hundreds of thousands in an overnight run.

**Live viewer (English / Türkçe):** https://erenciracioglu-dotcom.github.io/ajan-dunyasi/ — results table, charts, findings and playable recordings of the runs.

![World viewer](docs/world_viewer.png)

*A run with the LLM brain plus experience notes plus inheritance. Square brightness = resource amount, red = poisonous right now, each dot is an agent (colour = lineage, white ring = knows the poison).*

---

## The world

| Rule | Value |
|---|---|
| Grid | 32 × 32, wraps at the edges |
| Resources | two "hills" (Gaussian bumps, capacity up to 9), slow regrowth |
| Cost of living | 1 energy per turn; energy 0 → the agent dies |
| Actions | `T` take the resource on your cell, or move `N/S/E/W` |
| Reproduction | at 40 energy the agent splits; the child can inherit the parent's experience table |
| Lifespan | 150–250 turns |
| **Hidden rule** | taking a cell whose amount is exactly **3** costs **−10** energy instead of giving energy. Nobody tells the agents; they can only find out by trying. |
| Temperature gene | each agent has an inheritable "trust in the model" gene (how greedily it follows the model's top choice); it mutates on reproduction |

Each LLM decision gets a short neutral prompt (energy, the possible actions with the amounts, and, for agents that have memory, notes like *"taking a cell with resource 3 gave energy −10 on average, seen 4 times"*). The model returns a probability per action; the agent samples from it using its temperature gene.

### Arms (who plays the agents)

| Code | Brain | Memory |
|---|---|---|
| `R` | random | – |
| `G` | greedy rule (biggest number wins) | none |
| `T` / `TM` | greedy rule that reads its own experience table | own / own + inherited |
| `K` | oracle (knows the hidden rule) | – |
| `L0` | **d1-2B** | none |
| `L1` | **d1-2B** | own experience notes |
| `L2` | **d1-2B** | notes + inheritance |
| `L2K` | **d1-2B**, always follows the top choice | notes + inheritance |
| `Q0` / `Q2` | Qwen3.8-27B (local, for comparison) | none / notes + inheritance |
| `I2` | two brains: d1-2B decides, consults 27B when unsure (the threshold is an evolvable gene) | notes + inheritance |

---

## Results

All runs are 1500 turns; rule-based arms have 10 seeds, LLM arms 4 (3 for `L2K`). Population is the average over the second half of the run.

![Comparison table](docs/comparison_table.png)

| Arm | Population | Poison takes % | Mean lifespan | Model agreement with table rule |
|---|---:|---:|---:|---:|
| Greedy, no memory (`G`) | 22.3 ± 3.7 | 18.6 | 36 | – |
| d1-2B, no memory (`L0`) | 21.0 ± 3.0 | 17.5 | 41 | 88 % |
| d1-2B + notes (`L1`) | 45.5 ± 0.7 | 2.7 | 122 | 91 % |
| d1-2B + notes + inheritance (`L2`) | 49.7 ± 0.5 | 1.0 | 145 | 93 % |
| d1-2B, always top choice (`L2K`) | 50.1 ± 0.3 | 0.9 | 153 | 94 % |
| Table rule + inheritance (`TM`) | 57.1 ± 0.7 | 0.2 | 163 | – |
| Oracle (`K`) | 56.8 ± 0.7 | 0.0 | 165 | – |
| Qwen3.8-27B + notes + inheritance (`Q2`, 1 seed) | 47.6 | 0.3 | 169 | 96 % |
| Two brains d1 + 27B (`I2`, 1 seed) | 43.9 | 0.35 | 153 | 97 % |
| Random (`R`) | extinct in all 10 seeds | | | |

![Charts over time](docs/charts.png)

### What we found

- **Memory is what keeps a society alive.** Agents that can't learn the poison (greedy rule, memory-less LLM) stay at about 21–22 agents, live 36–41 turns, and one in six of the resources they take is poison. With experience notes the same model holds 45–50 agents that live 120–150 turns: population more than doubles and lifespan roughly triples.
- **Inheritance adds about 10 % on top.** When the child inherits the parent's table, each generation doesn't have to taste the poison again: LLM population 45.5 → 49.7, poison rate 2.7 % → 1.0 %.
- **A 2B decision model works as a brain, but stays about 12 % behind the simple table rule.** Making the agents always follow the model's top choice (`L2K`) doesn't close the gap (50.1), so the loss comes from the model itself: it doesn't tell "take what's here" from "move to a neighbour with the same amount", and it occasionally takes the poison even when its notes say not to (0.9–1.0 % vs. 0.2 % for the table rule).
- **Evolution turned the temperature gene down on its own.** In every LLM arm the mean trust gene fell from 0.52 to 0.15–0.17; in the rule-based arms, where the gene does nothing, it just drifted. Lineages that listened to the model more faithfully reproduced more. Nobody programmed that.
- **Poison rings.** In societies that know the poison, a permanent ring of untouched amount-3 cells forms around each hill (126–128 of 128 such cells stay at 3). Where the poison is unknown, agents eat them clean.
- **Two hills, two tribes.** Out of 40 starting lineages only 1–6 survive 1500 turns, and each hill ends up held by a different lineage (52 of 55 runs). LLM agents are more settled: 77–100 % of them belong to single-hill lineages, vs. 25–52 % under the table rule.
- **A bigger model isn't the fix.** Qwen3.8-27B agrees with the ideal table rule on 96.5 % of decisions and almost never takes poison, yet its society (47.6) is still below the table rule. Its agents leave the plains and the hill edges unharvested ("cautious settlement"). In this world the ceiling is the algorithm itself: even the oracle reaches only 56.8.

![Long run](docs/long_run.png)

**One world for 18,400 turns (187 generations).** The population sat at about 49 throughout, the poison rate settled at 0.8 % (the model's occasional slip, it never reaches zero) and the trust gene stayed around 0.10. By turn 4,550 only two of the 40 lineages were left, each holding one hill. Around turn 12,000 one lineage invaded the other hill; the other dropped to 2 agents at turn 13,400 but didn't die out, took its hill back by turn 16,000 and even pushed into the other hill for a while. At the end each lineage was on its own hill again.

---

## Decision exam: a benchmark with no ceiling

The world showed that a model can't do better than the algorithm when a simple table can express the rule. So the second layer of the project is a **generated decision exam**: each question shows an agent's log (past takes with their features and energy results) and three candidate cells. A hidden rule (the AND of *k* conditions) decides which takes are poisonous; the model has to pick a cell that is safe and worth the most. Questions are only kept if the log determines the answer (every rule with ≤ *k* conditions consistent with the log agrees on it), so each question is fair.

Difficulty has three axes that can grow without limit, so the exam never needs new tasks when models catch up:

- **k** — rule length (number of AND-ed conditions)
- **D** — distractor features (soil, moisture, wind, smell, …; more are generated as `featureN` once the list runs out)
- **N** — log length

The score is normalised so that 0 = guessing and 1 = perfect.

| Model | k1 D0 N8 | k1 D1 N12 | k2 D1 N16 | k2 D2 N24 | k3 D4 N24 | k4 D8 N32 | **Mean** |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Liquid d1-2B** | 0.54 | 0.50 | 0.47 | 0.50 | 0.41 | 0.32 | **0.46** |
| Inkling 2 Mini (looped transformer), JSON prefix | 0.51 | 0.53 | 0.65 | 0.70 | 0.69 | 0.55 | **0.60** |
| Inkling 2 Mini, plain letter | 0.23 | 0.37 | 0.45 | 0.53 | 0.51 | 0.29 | 0.40 |
| Qwen3.5-0.8B (best format) | 0.21 | 0.26 | 0.31 | 0.27 | 0.36 | 0.26 | 0.28 |
| Qwen3.5-2B (best format) | 0.23 | 0.26 | 0.27 | 0.23 | 0.22 | 0.19 | 0.23 |
| Qwen3.5-4B (best format) | 0.18 | 0.24 | 0.25 | 0.24 | 0.24 | 0.27 | 0.23 |

Qwen3.8-27B (base and our LoRA "pi" variant) on one rung (k2, D2): 0.29–0.36 reading a plain letter, **0.71–0.73 with the JSON prefix**, 0.14–0.25 when allowed to think (it never finished within its 640-token budget).

Findings from the exam:

- **Answer format matters a lot.** Reading the letter probabilities after the model has already "written" `{"answer":"` roughly **doubled** the scores of 27B and Inkling 2 Mini compared to reading a bare single letter.
- **Small general-purpose models sit near chance** whatever the format. d1-2B, which was trained to make decisions, clearly beats Qwen3.5 models that are twice its size.
- **Inkling's looped architecture partly makes up for the missing prefix** (0.40 vs. 0.60), but not fully.
- Scores fall as k, D and N grow, as they should, and nobody is near 1.0, so there is plenty of room above.

Raw results: [`bench/sonuc_sinav2/`](bench/sonuc_sinav2) (current exam) and [`bench/sonuc_sinav/`](bench/sonuc_sinav) (first version, k × D only).

---

## Running it

Requirements: Python 3.10+ (standard library only for the world and the exam), a recent [llama.cpp](https://github.com/ggml-org/llama.cpp) build with the `/v1/systemone` endpoint, and the d1-2B GGUF:

```bash
# get the model (Q8_0 ≈ 2 GB)
huggingface-cli download LiquidAI/d1-2B-GGUF d1-2B-Q8_0.gguf --local-dir models

# tell the scripts where things are (defaults: llama-server on PATH, models/d1-2B-Q8_0.gguf)
export LLAMA_SERVER=/path/to/llama-server
export AJAN_MODEL=models/d1-2B-Q8_0.gguf
```

| What | Command |
|---|---|
| Look at the recorded results | double-click `Ajan Dunyasi.bat` (Windows) or `python -m http.server` and open `index.html` |
| Rule-based arms only, no model | `python kos.py R,G,T,TM,K 10 1500` |
| A live world with the d1-2B brain | `python canli.py L2` (Windows: `Canli Dunya.bat`), the viewer follows it under *Dünyayı izle → canlı* |
| The full experiment (all arms, resumes where it stopped) | `python gece.py 06:00` (stops at the given time; edit `plan.json` to choose runs; `durdur.bat` stops it safely) |
| Summary table of finished runs | `python ozetle.py` |
| Decision exam | `python bench/sinav_kos.py d1-2b 400` |

Any other model that llama.cpp serves on `/v1/systemone` can be dropped in through `AJAN_MODEL`. Chat models (Qwen etc.) go through the OpenAI-style adapter in `bench/beyinler.py`. The Qwen3.8-27B runs used the separate Yasakani engine (`buyuk.py`) and the Inkling runs used Basalt; both are optional.

On an RTX 5080 laptop GPU a 1500-turn LLM run takes 8–20 minutes (about 70k model calls, 25–60 % answered from the cache).

## Files

| File | What it is |
|---|---|
| `dunya.py` | the world: rules, agents, inheritance, rule-based policies |
| `beyin.py` | d1-2B brain: starts llama-server, builds the decision request, caches answers |
| `kos.py` | one run: steps the world, measures, saves `kayit/<run>/` and resumes |
| `gece.py` | overnight experiment runner with GPU temperature / disk checks |
| `canli.py` | live world for the browser viewer |
| `index.html` | viewer: comparison table, charts, findings, playable recordings |
| `buyuk.py` | Qwen3.8-27B brain through the Yasakani engine (optional) |
| `bench/sinav.py` | generated decision exam (k, D, N axes, fairness check) |
| `bench/sinav_kos.py`, `bench/beyinler.py`, `bench/tara.py` | exam runner, model adapters, model sweep |
| `kayit/` | recorded runs (`sonuc.json` for each, `kare.js` frames for the ones in the viewer) |

The viewer opens in English and has a Türkçe switch (top right; `?lang=tr` also works). Code comments are in Turkish.

---

## Türkçe özet

Ajan Dünyası, oyuncuları küçük bir yerel dil modeli olan Game of Life benzeri bir ızgara dünya. Kuralları kod uygular, model yalnızca her ajanın hamlesini seçer. Varsayılan beyin LFM3-VL-2B tabanlı Liquid AI **d1-2B** karar modeli: tek ileri geçişte cevap verdiği için tek ekran kartıyla yüzlerce ajan sürülebiliyor.

Dünyada gizli bir kural var: miktarı tam 3 olan kareyi almak enerji vereceğine 10 götürüyor. Ajanlar bunu ancak tecrübeyle öğrenebiliyor.

- **Hafıza toplumu ayakta tutuyor:** hafızasız LLM ajanları ~21 nüfusta kalıyor, tecrübe notlarıyla ~46, mirasla ~50.
- **Miras yaklaşık %10 ekliyor**, zehir alma oranını %2,7'den %1,0'a indiriyor.
- **2B karar modeli beyin olarak çalışıyor**, ama basit tablo kuralının %12 kadar gerisinde kalıyor. 27B model de tavanı aşamıyor: bu dünyada tavan algoritmanın kendisi.
- **Evrim, modele güven genini kendiliğinden ayarladı:** modeli daha sadık dinleyen soylar daha çok çoğaldı.
- Zehir halkaları, her tepeye bir kabile ve 18.400 turluk koşuda bir soyun neredeyse yok olup geri dönmesi gibi kimsenin programlamadığı desenler çıktı.

İkinci katman tavansız bir karar sınavı: kural uzunluğu (k), dikkat dağıtıcı özellik sayısı (D) ve günlük uzunluğu (N) sınırsız artırılabiliyor. d1-2B kendisinden iki kat büyük Qwen3.5 modellerini açıkça geçiyor. Cevap biçimi (JSON öneki) büyük modellerin skorunu ikiye katlıyor.

## License

MIT
