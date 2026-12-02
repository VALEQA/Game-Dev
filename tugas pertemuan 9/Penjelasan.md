# Tugas Pertemuan 9 — NPC Survival Game dengan 4 Algoritma Decision-Making

**Nama:** Ahmad Faishal Baihaqi · **NIM:** 20240801192 · **Program:** Ilmu Komputer

Game Development — Tugas di Kelas: NPC pada Survival Game harus mampu **bertahan hidup**,
**menghadapi musuh**, **mengelola sumber daya**, dan **menyesuaikan perilaku saat kondisi berubah**.
Empat pendekatan dikerjakan, satu algoritma satu file, dan seluruh mekanisme keputusan
ditulis sendiri — **tanpa library decision-making**. Modul yang dipakai hanya `random`
(bawaan Python) untuk menggerakkan simulasi lingkungan.

## Isi folder

| File | Pendekatan | Mekanisme keputusan |
|---|---|---|
| `npc_survival_decision_tree.py` | Decision Tree | `DecisionNode` (kondisi biner) + `ActionNode` (daun); pohon ditelusuri ulang tiap tick |
| `npc_survival_behavior_tree.py` | Behaviour Tree | `Selector` / `Sequence` / `Condition` / `Action` / `Task` dengan status SUCCESS–FAILURE–RUNNING |
| `npc_survival_fuzzy_logic.py` | Fuzzy Logic | Fungsi keanggotaan μ, kekuatan aturan (`min`/`max`), defuzzifikasi argmax + prioritas saat tie |
| `npc_survival_markov.py` | Markov Systems | Matriks transisi 3×3 tervalidasi, pengundian state, bias kondisi, `π·P` dihitung manual |

Keempatnya memakai model dunia yang sama (`World`: health, ammo, medkit, ration, wood, hunger,
musuh terlihat, jarak) dan set aksi yang sama (ATTACK, APPROACH, TAKE_COVER, RETREAT, HEAL, EAT,
FORAGE, RESTOCK_AMMO, PATROL), sehingga keputusan tiap pendekatan bisa dibandingkan langsung.

## Cara menjalankan

```bash
python npc_survival_decision_tree.py
python npc_survival_behavior_tree.py
python npc_survival_fuzzy_logic.py
python npc_survival_markov.py
```

Setiap file mencetak:

1. keputusan per tick **beserta jejak penalarannya** (jalur pohon, jejak node, kekuatan aturan, atau baris transisi);
2. ringkasan (HP akhir, musuh dikalahkan, total damage, sisa persediaan) dan frekuensi keputusan;
3. skenario tambahan untuk membuktikan cabang cadangan bekerja.

## Contoh materi yang diverifikasi program

| Pendekatan | Contoh materi | Hasil program |
|---|---|---|
| Decision Tree | `s = (h=70, a=15, d=5)` | `ATTACK` (C1 = 0, C2 = 1, C3 = 1) |
| Fuzzy Logic | `HP 35, jarak 4 m` | `RETREAT = DEFEND = 0.5` → tie dimenangkan `RETREAT` |
| Markov | `π₀ = [1 0 0]` | `π₁ = [0.60 0.35 0.05]`, `π₂ = [0.455 0.460 0.085]` |

## Hasil simulasi

| Algoritma | Skenario utama (20 tick) | Skenario darurat (10 tick) | Skenario kritis |
|---|---|---|---|
| Decision Tree | survive | survive | — |
| Behaviour Tree | survive | survive | — |
| Fuzzy Logic | survive | survive | survive 6 tick (6× RETREAT) |
| Markov | survive | survive | survive 8 tick, dua seed berbeda urutan |

Skenario darurat mengosongkan medkit, bekal, amunisi, dan kayu sekaligus — dipakai untuk
membuktikan cabang cadangan (`FORAGE`, `TAKE_COVER`, `RETREAT`) benar-benar dieksekusi,
bukan hanya ditulis di komentar.

## Catatan desain

- **Decision Tree tidak punya status RUNNING**: keputusan dihitung ulang dari nol setiap tick,
  jadi aksi yang butuh waktu harus diputuskan berulang.
- **Behaviour Tree punya `Task` berdurasi**: memakai medkit butuh 2 tick, sehingga tick pertama
  mengembalikan `RUNNING` dan baru `SUCCESS` saat aksinya tuntas. Inilah bedanya dengan decision tree.
- **Fuzzy Logic** memakai operator `min` untuk AND, `max` untuk OR (satu aksi punya beberapa jalan
  masuk), lalu argmax dengan daftar `PRIORITAS` agar hasil tie deterministik. Ada juga aturan
  cadangan "HP rendah tanpa medkit → RETREAT" supaya NPC tidak berpatroli dalam keadaan sekarat
  ketika semua aturan lain bernilai 0.
- **Markov** memakai matriks 3×3 dari materi (baris berjumlah 1, divalidasi `assert`). Kondisi
  permainan dipakai sebagai **bias** yang mengalikan baris transisi lalu dinormalisasi: sifat
  Markov (keputusan bergantung pada state saat ini) tetap ada, tetapi NPC tetap responsif.
