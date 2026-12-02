"""
Tugas di Kelas - Game AI Decision-Making
Pendekatan : Decision Tree
Nama       : Ahmad Faishal Baihaqi
NIM        : 20240801192
Program    : Ilmu Komputer

Ketentuan tugas: seluruh mekanisme pengambilan keputusan dibuat sendiri dengan
Python, tanpa library khusus decision-making. Modul yang dipakai hanya random
(bawaan Python) untuk menggerakkan simulasi lingkungan.

Decision Tree memilih tindakan dengan menelusuri pohon kondisi biner
(C_i : S -> {0,1}) sampai mencapai node tindakan. Tidak ada status RUNNING:
setiap tick keputusan dihitung ulang dari kondisi saat itu. Konsekuensinya,
tindakan yang butuh beberapa tick ("berjalan ke tempat berlindung") harus
diulang keputusannya setiap tick, dan hal ini memang sifat dasar decision tree
dibandingkan behaviour tree.

Atribut keadaan yang dipakai: h (health), a (amunisi), d (jarak musuh),
e (keberadaan musuh), g (tingkat kelaparan), serta persediaan medkit/bekal/kayu.
Struktur pohon dibangun di build_tree(); urutan prioritasnya mengikuti
kebutuhan tugas: bertahan hidup -> hadapi musuh -> kelola sumber daya.
"""

import random

# ---------------------------------------------------------------------------
# 1. Node pohon keputusan
#    Decision node  : mengevaluasi kondisi, meneruskan ke salah satu cabang
#    Action node    : menentukan tindakan akhir (daun)
# ---------------------------------------------------------------------------
class DecisionNode:
    def __init__(self, question, condition, if_true, if_false):
        self.question = question
        self.condition = condition
        self.if_true = if_true
        self.if_false = if_false

    def evaluate(self, w, path):
        result = bool(self.condition(w))
        path.append(f"{self.question} -> {'ya' if result else 'tidak'}")
        branch = self.if_true if result else self.if_false
        return branch.evaluate(w, path)


class ActionNode:
    def __init__(self, action):
        self.action = action

    def evaluate(self, w, path):
        path.append(f"[{self.action}]")
        return self.action


# ---------------------------------------------------------------------------
# 2. Dunia simulasi
# ---------------------------------------------------------------------------
class World:
    def __init__(self, seed=7):
        self.rng = random.Random(seed)
        self.health = 60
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

    # ---- eksekusi tindakan ----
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
        return True

    def retreat(self):
        self.in_cover = False
        self.distance = min(20.0, self.distance + 5.0)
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
# 3. Pohon keputusan NPC
# ---------------------------------------------------------------------------
def build_tree():
    """Pohon dievaluasi dari akar ke daun; cabang pertama yang kondisinya
    terpenuhi menentukan tindakan. Urutan prioritas: HP kritis, kelaparan
    kritis, tempur, sumber daya, amunisi, patroli."""

    # cabang tempur: dipakai dua kali (dalam jangkauan / di luar jangkauan)
    def cabang_amunisi_habis():
        return DecisionNode("Kayu >= 3", lambda w: w.wood >= 3,
                            ActionNode("RESTOCK_AMMO"), ActionNode("TAKE_COVER"))

    cabang_tempur = DecisionNode(
        "Jarak <= 8 m", lambda w: w.distance <= 8.0,
        DecisionNode("Ada amunisi", lambda w: w.ammo > 0,
                     ActionNode("ATTACK"), cabang_amunisi_habis()),
        DecisionNode("Ada amunisi", lambda w: w.ammo > 0,
                     ActionNode("APPROACH"), cabang_amunisi_habis()),
    )

    cabang_sumber_daya = DecisionNode(
        "Lapar >= 60", lambda w: w.hunger >= 60,
        DecisionNode("Bekal tersedia", lambda w: w.ration > 0,
                     ActionNode("EAT"), ActionNode("FORAGE")),
        DecisionNode("Amunisi < 5", lambda w: w.ammo < 5,
                     DecisionNode("Kayu >= 3", lambda w: w.wood >= 3,
                                  ActionNode("RESTOCK_AMMO"), ActionNode("PATROL")),
                     ActionNode("PATROL")),
    )

    return DecisionNode(
        "HP < 25", lambda w: w.health < 25,
        DecisionNode("Medkit tersedia", lambda w: w.medkit > 0,
                     ActionNode("HEAL"), ActionNode("RETREAT")),
        DecisionNode(
            "Lapar >= 85", lambda w: w.hunger >= 85,
            DecisionNode("Bekal tersedia", lambda w: w.ration > 0,
                         ActionNode("EAT"), ActionNode("FORAGE")),
            DecisionNode("Musuh terlihat", lambda w: w.enemy_visible,
                         cabang_tempur, cabang_sumber_daya),
        ),
    )


# ---------------------------------------------------------------------------
# 4. Simulasi
# ---------------------------------------------------------------------------
def simulate(ticks=20, seed=7, world=None, label=""):
    world = world or World(seed=seed)
    tree = build_tree()
    decisions = []
    if label:
        print(label + "\n")

    for t in range(1, ticks + 1):
        state = (world.health, world.ammo, world.medkit, world.ration,
                 world.wood, world.hunger, world.enemy_visible, world.distance)

        path = []
        action = tree.evaluate(world, path)
        ok = world.execute(action)
        decisions.append(action)

        hp, ammo, medkit, ration, wood, hunger, enemy, dist = state
        print(f"Tick {t:>2} | HP {hp:>3} | Ammo {ammo:>2} | Medkit {medkit} | Bekal {ration} | "
              f"Kayu {wood:>2} | Lapar {hunger:>3} | "
              f"Musuh {'ya   ' if enemy else 'tidak'} @{dist:>4.1f} m -> {action}"
              + ("" if ok else "  (gagal dijalankan)"))
        print(f"         pohon: {' > '.join(path)}")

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


def uji_contoh_slide():
    """Memverifikasi contoh pada slide: s=(h=70, a=15, d=5) -> ATTACK."""
    class Contoh:
        health, ammo, medkit, ration, wood = 70, 15, 1, 2, 4
        hunger, enemy_visible, distance = 30, True, 5.0

    path = []
    hasil = build_tree().evaluate(Contoh(), path)
    print("Uji contoh slide: C1 = (h < 25) =", int(Contoh.health < 25),
          "| C2 = (jarak <= 8) =", int(Contoh.distance <= 8.0),
          "| C3 = (amunisi > 0) =", int(Contoh.ammo > 0))
    print("Pohon menghasilkan:", hasil, "\n")
    assert hasil == "ATTACK", "contoh slide harus menghasilkan ATTACK"


if __name__ == "__main__":
    uji_contoh_slide()
    print("Simulasi NPC survival game dengan Decision Tree (20 tick)\n")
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
