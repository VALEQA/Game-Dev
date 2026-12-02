"""
Tugas di Kelas - Game AI Decision-Making
Pendekatan : Fuzzy Logic
Nama       : Ahmad Faishal Baihaqi
NIM        : 20240801192
Program    : Ilmu Komputer

Ketentuan tugas: seluruh mekanisme pengambilan keputusan dibuat sendiri dengan
Python, tanpa library khusus decision-making. Modul yang dipakai hanya random
(bawaan Python) untuk menggerakkan simulasi lingkungan.

Fuzzy Logic tidak memakai batas tegas benar/salah. Derajat keanggotaan berada
pada rentang [0,1], sehingga kondisi seperti "HP rendah" dan "HP sedang" dapat
berlaku bersamaan dengan bobot berbeda. Alur inferensi:

  1. Fuzzifikasi : hitung mu_Low, mu_Medium, mu_High dari HP, mu_Near /
                   mu_Far dari jarak musuh, serta mu_Hungry dari kelaparan.
  2. Rule        : kekuatan tiap aturan = min (operator AND) dari
                   derajat keanggotaan antesedennya.
  3. Defuzzifikasi: pilih tindakan dengan kekuatan terbesar (argmax). Bila ada
                   nilai yang sama, dipakai urutan prioritas yang ditetapkan
                   pada PRIORITAS agar hasilnya deterministik.

Fungsi keanggotaan memakai bentuk yang sama dengan materi kuliah:
  mu_Low(h)    = 1 bila h<=20; (50-h)/30 bila 20<h<50; 0 bila h>=50
  mu_Medium(h) = (h-20)/30 bila 20<h<=50; (80-h)/30 bila 50<h<80; 0 lainnya
  mu_High(h)   = (h-50)/30 bila 50<h<80; 1 bila h>=80; 0 bila h<=50
  mu_Near(d)   = clip((10-d)/8, 0, 1)
"""

import random

# ---------------------------------------------------------------------------
# 1. Fungsi keanggotaan
# ---------------------------------------------------------------------------
def clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def mu_low(h):
    """HP rendah: penuh sampai 20, turun linear sampai 50."""
    if h <= 20:
        return 1.0
    if h < 50:
        return (50 - h) / 30.0
    return 0.0


def mu_medium(h):
    """HP sedang: naik 20->50, turun 50->80."""
    if h <= 20 or h >= 80:
        return 0.0
    if h <= 50:
        return (h - 20) / 30.0
    return (80 - h) / 30.0


def mu_high(h):
    """HP tinggi: nol sampai 50, penuh mulai 80."""
    if h <= 50:
        return 0.0
    if h < 80:
        return (h - 50) / 30.0
    return 1.0


def mu_near(d):
    """Musuh dekat: 1 bila berimpit, 0 bila jarak >= 10 m."""
    return clip((10.0 - d) / 8.0)


def mu_far(d):
    return clip((d - 8.0) / 6.0)


def mu_close(d):
    """Musuh nyaris berhadapan (<=4 m): tidak ada ruang untuk menghindar."""
    return clip((4.0 - d) / 2.0)


def mu_hungry(g):
    """Kelaparan: mulai terasa di 40, penuh pada 85."""
    return clip((g - 40.0) / 45.0)


def mu_safe(h):
    """Aman untuk bertindak santai: kebalikan keanggotaan HP rendah."""
    return 1.0 - mu_low(h)


# ---------------------------------------------------------------------------
# 2. Basis aturan dan mesin inferensi
# ---------------------------------------------------------------------------
# Urutan pada daftar ini juga menjadi urutan prioritas saat terjadi tie.
# Keselamatan diri didahulukan, lalu kebutuhan bertahan hidup, baru tempur.
PRIORITAS = ["HEAL", "RETREAT", "EAT", "FORAGE", "ATTACK", "TAKE_COVER",
             "APPROACH", "RESTOCK_AMMO", "PATROL"]


def evaluate_rules(w):
    """Kembalikan dict {tindakan: kekuatan} hasil inferensi fuzzy.

    Kekuatan aturan memakai operator min (AND fuzzy). Untuk tindakan yang
    punya lebih dari satu jalan masuk (misalnya serang saat HP tinggi, atau
    tetap serang saat HP sedang bila amunisi penuh) dipakai operator max
    (OR fuzzy) di antara aturan-aturan tersebut.
    """
    h, d, g = w.health, w.distance, w.hunger
    low, medium, high = mu_low(h), mu_medium(h), mu_high(h)
    near, far, close = mu_near(d), mu_far(d), mu_close(d)
    hungry, safe = mu_hungry(g), mu_safe(h)

    ammo_ok = 1.0 if w.ammo > 0 else 0.0
    ammo_rich = clip(w.ammo / 10.0)                 # penuh pada 10 butir
    ammo_low = clip((6 - w.ammo) / 5.0 + 0.3)       # mendesak saat amunisi 0
    has_medkit = 1.0 if w.medkit > 0 else 0.0
    has_ration = 1.0 if w.ration > 0 else 0.0
    has_wood = clip((w.wood - 2) / 3.0)             # 0 bila kayu<=2, 1 bila kayu>=5
    not_prime = clip(medium + low)                  # HP belum prima

    rules = {
        # --- bertahan hidup ---
        # HP rendah tetapi musuh jauh: minum medkit sebelum terlambat
        "HEAL": min(low, has_medkit, 1.0 - near),
        # HP rendah dan musuh dekat: mundur menjauh.
        # Ditambah aturan cadangan: HP rendah tanpa medkit berarti tidak ada
        # cara memulihkan diri, sehingga mundur tetap lebih aman daripada
        # berpatroli sekarat meskipun musuh sedang di luar jangkauan.
        "RETREAT": max(min(low, near), 0.35 * low * (1.0 - has_medkit)),
        # kelaparan: makan bekal, bila habis cari makan
        "EAT": min(hungry, has_ration),
        "FORAGE": min(hungry, 1.0 - has_ration),

        # --- menghadapi musuh (mengikuti aturan R1-R3 pada materi) ---
        # R3  HP tinggi dan musuh dekat  -> Attack.
        #     Ditambah aturan cadangan: bila musuh sudah berhadapan (<=4 m)
        #     NPC tidak punya ruang menghindar, sehingga menyerang lebih
        #     masuk akal daripada berlindung (OR fuzzy).
        "ATTACK": max(min(high, near, ammo_ok), min(close, ammo_ok, safe)),
        # R2  HP sedang dan musuh dekat  -> Defend (di sini: mencari perlindungan).
        #     Ditambah satu aturan cadangan: HP belum prima dan amunisi menipis
        #     juga harus berlindung, meskipun HP masih tinggi.
        "TAKE_COVER": max(min(medium, near),
                          min(not_prime, near, clip(1.0 - ammo_rich))),
        # musuh masih terlihat tetapi sudah jauh: dekati sampai masuk jangkauan
        "APPROACH": min(far, ammo_ok, safe),

        # --- mengelola sumber daya ---
        "RESTOCK_AMMO": min(safe, has_wood, ammo_low),

        # --- perilaku bawaan: bobotnya sengaja kecil agar hanya terpilih
        #     ketika tidak ada aturan yang lebih mendesak ---
        "PATROL": 0.30 * min(safe, 1.0 - hungry, 1.0 - near),
    }

    if not w.enemy_visible:
        for k in ("ATTACK", "APPROACH", "TAKE_COVER", "RETREAT"):
            rules[k] = 0.0
        rules["PATROL"] = max(rules["PATROL"], 0.40)

    return rules


def decide(w):
    """Defuzzifikasi: ambil tindakan dengan kekuatan terbesar; bila terjadi
    nilai sama (tie), dipakai urutan PRIORITAS agar hasilnya deterministik."""
    scores = evaluate_rules(w)
    rank = {name: i for i, name in enumerate(PRIORITAS)}
    best_action, best_score = max(
        scores.items(), key=lambda kv: (round(kv[1], 6), -rank[kv[0]]))

    # Tidak ada aturan yang aktif (semua kekuatan 0): jangan biarkan NPC diam,
    # gunakan tindakan bawaan PATROL.
    if round(best_score, 6) <= 0:
        return "PATROL", scores
    return best_action, scores


# ---------------------------------------------------------------------------
# 3. Dunia simulasi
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

    def attack(self):
        if self.ammo <= 0 or self.distance > 8.0:
            return False
        self.ammo -= 1
        self.enemy_hp -= 30
        if self.enemy_hp <= 0:
            self.kills += 1
            self.enemy_visible = False
            self.enemy_hp = 100
            self.distance = 18.0
        return True

    def approach(self):
        self.in_cover = False
        self.distance = max(2.0, self.distance - 4.0)
        return True

    def take_cover(self):
        self.in_cover = True
        self.health = min(100, self.health + 3)   # berlindung = memulihkan diri
        return True

    def retreat(self):
        self.in_cover = False
        self.distance = min(20.0, self.distance + 5.0)
        self.health = min(100, self.health + 2)
        return True

    def heal(self):
        if self.medkit <= 0:
            return False
        self.medkit -= 1
        self.health = min(100, self.health + 35)
        return True

    def eat(self):
        if self.ration <= 0:
            return False
        self.ration -= 1
        self.hunger = max(0, self.hunger - 45)
        return True

    def forage(self):
        self.in_cover = False
        self.ration += 1
        self.wood += 2
        return True

    def restock_ammo(self):
        if self.wood < 3:
            return False
        self.wood -= 3
        self.ammo += 5
        return True

    def patrol(self):
        self.in_cover = False
        self.health = min(100, self.health + 3)
        self.hunger = min(100, self.hunger + 2)
        return True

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

    def execute(self, action):
        return {
            "ATTACK": self.attack,
            "APPROACH": self.approach,
            "TAKE_COVER": self.take_cover,
            "RETREAT": self.retreat,
            "HEAL": self.heal,
            "EAT": self.eat,
            "FORAGE": self.forage,
            "RESTOCK_AMMO": self.restock_ammo,
            "PATROL": self.patrol,
        }[action]()


# ---------------------------------------------------------------------------
# 4. Simulasi
# ---------------------------------------------------------------------------
def contoh_slide():
    """Memverifikasi contoh pada materi: HP 35, jarak 4 m.

    mu_Low(35) = (50-35)/30 = 0.5 ; mu_Medium(35) = (35-20)/30 = 0.5 ;
    mu_High(35) = 0 ; mu_Near(4) = (10-4)/8 = 0.75
      -> Retreat 0.50 | TAKE_COVER 0.50 | Attack 0.00  (tie)
    """
    class Contoh:
        health, ammo, medkit, ration, wood = 35, 10, 2, 2, 4
        hunger, enemy_visible, distance = 30, True, 4.0

    scores = evaluate_rules(Contoh())
    print(f"contoh slide: mu_Low={mu_low(35):.2f} mu_Medium={mu_medium(35):.2f} "
          f"mu_High={mu_high(35):.2f} mu_Near(4)={mu_near(4.0):.2f}")
    print("kekuatan aturan:", {k: round(v, 2) for k, v in scores.items() if v > 0})
    print("keputusan (tie -> prioritas):", decide(Contoh())[0], "\n")


def simulate(ticks=20, seed=7, world=None, label=""):
    world = world or World(seed=seed)
    decisions = []
    if label:
        print(label + "\n")

    for t in range(1, ticks + 1):
        state = (world.health, world.ammo, world.medkit, world.ration,
                 world.wood, world.hunger, world.enemy_visible, world.distance)

        action, scores = decide(world)
        ok = world.execute(action)
        decisions.append(action)

        top = sorted(((k, v) for k, v in scores.items() if v > 0),
                     key=lambda kv: -kv[1])[:3]
        rincian = ", ".join(f"{k}={v:.2f}" for k, v in top)

        hp, ammo, medkit, ration, wood, hunger, enemy, dist = state
        print(f"Tick {t:>2} | HP {hp:>3} | Ammo {ammo:>2} | Medkit {medkit} | Bekal {ration} | "
              f"Kayu {wood:>2} | Lapar {hunger:>3} | "
              f"Musuh {'ya   ' if enemy else 'tidak'} @{dist:>4.1f} m -> {action}"
              + ("" if ok else "  (gagal dijalankan)"))
        print(f"         fuzzy: {rincian if rincian else 'tidak ada aturan aktif'}")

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
    for d in decisions:
        hist[d] = hist.get(d, 0) + 1
    print("Frekuensi keputusan:", ", ".join(f"{k}={v}" for k, v in sorted(hist.items())))
    return decisions


if __name__ == "__main__":
    contoh_slide()
    print("Simulasi NPC survival game dengan Fuzzy Logic (20 tick)\n")
    simulate(ticks=20, seed=7)

    darurat = World(seed=11)
    darurat.medkit = 0
    darurat.ration = 0
    darurat.ammo = 0
    darurat.wood = 0
    darurat.hunger = 88
    darurat.health = 75
    print("\n" + "=" * 78)
    simulate(ticks=10, world=darurat,
             label="Skenario darurat: medkit, bekal, amunisi, dan kayu habis (10 tick)")

    # Skenario ketiga: HP rendah tanpa medkit dan musuh sudah dekat,
    # untuk menunjukkan aturan R1 (HP rendah + musuh dekat -> RETREAT).
    kritis = World(seed=3)
    kritis.health = 20
    kritis.medkit = 0
    kritis.ammo = 6
    kritis.hunger = 30
    kritis.distance = 4.0
    print("\n" + "=" * 78)
    simulate(ticks=6, world=kritis,
             label="Skenario kritis: HP 20, tanpa medkit, musuh 4 m (6 tick)")
