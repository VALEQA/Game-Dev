"""
Tugas di Kelas - Game AI Decision-Making
Pendekatan : Markov Systems (Markov Chain)
Nama       : Ahmad Faishal Baihaqi
NIM        : 20240801192
Program    : Ilmu Komputer

Ketentuan tugas: seluruh mekanisme pengambilan keputusan dibuat sendiri dengan
Python, tanpa library khusus decision-making. Modul yang dipakai hanya random
(bawaan Python) untuk menggerakkan simulasi lingkungan.

Markov Systems menentukan perilaku berikutnya berdasarkan probabilitas, bukan
aturan pasti. State NPC:

    S = {PATROL, ATTACK, RETREAT}

Aturan main:
  - Setiap state memiliki baris probabilitas transisi P_ij yang jumlahnya 1.
  - Perpindahan state diundi dari baris matriks tersebut, sehingga NPC tidak
    selalu melakukan hal yang sama pada kondisi yang sama.
  - Kondisi permainan dipakai sebagai pengali (bias) pada baris transisi:
    misalnya HP rendah memperbesar peluang pindah ke RETREAT, dan musuh yang
    sangat dekat memperbesar peluang ATTACK. Dengan begitu sifat Markov
    (keputusan bergantung pada state saat ini) tetap berlaku, sementara NPC
    tetap responsif terhadap perubahan kondisi.

Distribusi state juga dilacak: pi_{t+1} = pi_t * P (perkalian vektor baris
dengan matriks, dihitung manual tanpa numpy), lalu ditampilkan di akhir agar
terlihat perilaku jangka panjang NPC.
"""

import random

STATES = ["PATROL", "ATTACK", "RETREAT"]

# Matriks transisi dasar P (baris = state asal, kolom = state tujuan).
# Setiap baris berjumlah 1 sesuai sifat rantai Markov.
MATRIX = {
    #           PATROL  ATTACK  RETREAT
    "PATROL":  [0.60,   0.35,   0.05],
    "ATTACK":  [0.20,   0.70,   0.10],
    "RETREAT": [0.50,   0.10,   0.40],
}


def validate_matrix(matrix):
    """Pastikan setiap baris berjumlah 1; kesalahan ketik pada matriks akan
    menggeser seluruh hasil simulasi tanpa terlihat."""
    for state, row in matrix.items():
        total = sum(row)
        assert abs(total - 1.0) < 1e-9, f"baris {state} berjumlah {total}, harus 1"
    return matrix


def condition_bias(w, from_state):
    """Bias baris transisi sesuai kondisi permainan saat ini.

    Nilai bias dikalikan ke kolom tujuan lalu dinormalisasi, sehingga baris
    tetap berjumlah 1. Bias ini yang membuat NPC "menyesuaikan perilaku"
    terhadap perubahan kondisi, tanpa menghilangkan sifat probabilistiknya.
    """
    bias = {s: 1.0 for s in STATES}

    # HP rendah: dorong kuat ke RETREAT, tekan ATTACK
    if w.health < 30:
        bias["RETREAT"] *= 12.0
        bias["ATTACK"] *= 0.05
        # saat sekarat, berpatroli santai bukan pilihan yang wajar
        bias["PATROL"] *= 0.05
    elif w.health < 55:
        bias["RETREAT"] *= 2.0
        bias["ATTACK"] *= 0.6

    # musuh berhadapan: dorong ATTACK bila amunisi ada
    if w.enemy_visible and w.distance <= 8.0 and w.ammo > 0:
        bias["ATTACK"] *= 2.5
        bias["RETREAT"] *= 0.6

    # tanpa amunisi: mustahil menyerang
    if w.ammo <= 0:
        bias["ATTACK"] = 0.0
        bias["RETREAT"] *= 1.5

    # tidak ada musuh: patroli lebih masuk akal
    if not w.enemy_visible:
        bias["ATTACK"] = 0.0
        bias["PATROL"] *= 2.0

    return bias


def next_row(from_state, bias):
    """Baris transisi efektif = P[from_state] * bias, dinormalisasi."""
    row = [MATRIX[from_state][i] * bias[STATES[i]] for i in range(len(STATES))]
    total = sum(row)
    if total <= 0:                      # semua tujuan terblokir
        return [1.0, 0.0, 0.0]          # jatuh ke PATROL
    return [x / total for x in row]


def advance_distribution(pi, matrix):
    """pi_{t+1} = pi_t * P, dihitung manual (vektor baris x matriks)."""
    n = len(STATES)
    return [sum(pi[i] * matrix[STATES[i]][j] for i in range(n)) for j in range(n)]


def print_matrix():
    print("Matriks transisi P (baris = state asal, kolom = state tujuan)")
    print("            " + "".join(f"{s:>9}" for s in STATES) + "   jumlah")
    for s in STATES:
        row = MATRIX[s]
        print(f"  {s:<10}" + "".join(f"{v:>9.2f}" for v in row) + f"   {sum(row):.2f}")
    print()


# ---------------------------------------------------------------------------
# Dunia simulasi
# ---------------------------------------------------------------------------
class World:
    def __init__(self, seed=7):
        self.rng = random.Random(seed)
        self.health = 88
        self.ammo = 10
        self.medkit = 2
        self.ration = 3
        self.wood = 4
        self.hunger = 40
        self.enemy_visible = True
        self.enemy_hp = 100
        self.distance = 12.0
        self.in_cover = False
        self.kills = 0
        self.damage_taken = 0

    # ---- aksi yang dijalankan sesuai state terpilih ----
    def do_patrol(self):
        self.in_cover = False
        self.health = min(100, self.health + 3)
        # sambil berpatroli, NPC memanfaatkan waktu untuk makan bila lapar
        if self.hunger >= 65:
            if self.ration > 0:
                self.ration -= 1
                self.hunger = max(0, self.hunger - 40)
                return "PATROL+EAT"
            self.wood += 2
            self.ration += 1
            return "PATROL+FORAGE"
        if self.ammo < 5 and self.wood >= 3:
            self.wood -= 3
            self.ammo = min(10, self.ammo + 5)
            return "PATROL+RESTOCK"
        return "PATROL"

    def do_attack(self):
        if self.ammo <= 0 or not self.enemy_visible:
            return "ATTACK(gagal)"
        if self.distance > 8.0:
            self.distance = max(2.0, self.distance - 4.0)
            return "APPROACH"
        self.ammo -= 1
        self.in_cover = False
        self.enemy_hp -= 30
        if self.enemy_hp <= 0:
            self.kills += 1
            self.enemy_visible = False
            self.enemy_hp = 100
            self.distance = 18.0
        return "ATTACK"

    def do_retreat(self):
        self.in_cover = False
        self.distance = min(20.0, self.distance + 5.0)
        # mundur sambil memakai medkit bila tersedia dan HP rendah
        if self.health < 45 and self.medkit > 0:
            self.medkit -= 1
            self.health = min(100, self.health + 30)
            return "RETREAT+HEAL"
        self.health = min(100, self.health + 2)
        return "RETREAT"

    def step_environment(self):
        self.hunger = min(100, self.hunger + 5)
        if self.enemy_visible:
            self.distance = min(20.0, max(2.0, self.distance + self.rng.choice([-3.0, -2.0, 0.0, 2.0])))
            if self.distance <= 10.0:
                hit = 3 if self.in_cover else 8
                self.health -= hit
                self.damage_taken += hit
        else:
            if self.rng.random() < 0.4:
                self.enemy_visible = True
                self.distance = self.rng.choice([9.0, 12.0, 15.0])
        if self.hunger >= 90:
            self.health -= 4
            self.damage_taken += 4
        self.health = max(0, self.health)


# ---------------------------------------------------------------------------
# Simulasi
# ---------------------------------------------------------------------------
def simulate(ticks=20, seed=7, world=None, label="", start_state="PATROL"):
    world = world or World(seed=seed)
    if label:
        print(label + "\n")

    state = start_state
    pi = [1.0 if s == start_state else 0.0 for s in STATES]
    logs = []

    print(f"Distribusi awal pi_0 (state {start_state}): "
          + ", ".join(f"{s}={v:.2f}" for s, v in zip(STATES, pi)))

    for t in range(1, ticks + 1):
        st = (world.health, world.ammo, world.medkit, world.ration,
              world.wood, world.hunger, world.enemy_visible, world.distance)

        bias = condition_bias(world, state)
        row = next_row(state, bias)

        # pengundian state berikutnya dari baris transisi efektif
        target = world.rng.choices(STATES, weights=row)[0]

        # aksi dijalankan pada state tujuan
        action = {"PATROL": world.do_patrol,
                  "ATTACK": world.do_attack,
                  "RETREAT": world.do_retreat}[target]()
        logs.append(target)

        hp, ammo, medkit, ration, wood, hunger, enemy, dist = st
        p_row = "/".join(f"{v:.2f}" for v in row)
        print(f"Tick {t:>2} | HP {hp:>3} | Ammo {ammo:>2} | Medkit {medkit} | Bekal {ration} | "
              f"Kayu {wood:>2} | Lapar {hunger:>3} | "
              f"Musuh {'ya   ' if enemy else 'tidak'} @{dist:>4.1f} m")
        print(f"         {state} -> {target}  [P: {p_row}]  aksi: {action}")

        state = target
        world.step_environment()
        if world.health <= 0:
            print(f"\nNPC tewas pada tick {t}.")
            break
    else:
        print(f"\nNPC bertahan sampai tick {ticks}.")

    print("\n=== Ringkasan ===")
    print(f"Musuh dikalahkan : {world.kills}")
    print(f"HP akhir         : {world.health}")
    print(f"Total damage     : {world.damage_taken}")
    print(f"Sisa amunisi/bekal/kayu/medkit: {world.ammo}/{world.ration}/{world.wood}/{world.medkit}")
    hist = {}
    for d in logs:
        hist[d] = hist.get(d, 0) + 1
    print("Waktu di setiap state:", ", ".join(f"{k}={v}" for k, v in sorted(hist.items())))

    # distribusi state bila P dipakai apa adanya (tanpa bias kondisi)
    pi1 = advance_distribution(pi, MATRIX)
    pi2 = advance_distribution(pi1, MATRIX)
    pi5 = pi2
    for _ in range(3):
        pi5 = advance_distribution(pi5, MATRIX)
    fmt = lambda v: ", ".join(f"{s}={x:.3f}" for s, x in zip(STATES, v))
    print("pi_1 = pi_0 * P :", fmt(pi1))
    print("pi_2 = pi_1 * P :", fmt(pi2))
    print("pi_5            :", fmt(pi5))
    return logs


if __name__ == "__main__":
    validate_matrix(MATRIX)
    print_matrix()

    # contoh pada materi: pi_0 = [1 0 0] -> pi_1 = [0.60 0.35 0.05]
    pi0 = [1.0, 0.0, 0.0]
    pi1 = advance_distribution(pi0, MATRIX)
    pi2 = advance_distribution(pi1, MATRIX)
    print("Uji contoh materi: pi_1 =", [round(v, 2) for v in pi1],
          "| pi_2 =", [round(v, 2) for v in pi2], "\n")

    print("Simulasi NPC survival game dengan Markov Systems (20 tick)\n")
    simulate(ticks=20, seed=7)

    darurat = World(seed=11)
    darurat.medkit = 0
    darurat.ration = 0
    darurat.ammo = 0
    darurat.wood = 0
    darurat.hunger = 88
    darurat.health = 70
    print("\n" + "=" * 78)
    simulate(ticks=10, world=darurat,
             label="Skenario darurat: medkit, bekal, amunisi, dan kayu habis (10 tick)")

    # Skenario kritis dijalankan dua kali dengan benih berbeda untuk
    # menunjukkan sifat probabilistik Markov: kondisi awal sama, urutan
    # keputusan bisa berbeda.
    for benih in (1, 10):
        kritis = World(seed=benih)
        kritis.health = 22
        kritis.medkit = 0
        kritis.hunger = 30
        kritis.distance = 4.0
        print("\n" + "=" * 78)
        simulate(ticks=8, world=kritis,
                 label=f"Skenario kritis: HP 22, tanpa medkit, musuh 4 m "
                       f"(8 tick, random seed {benih})")
