"""
Tugas di Kelas - Game AI Decision-Making
Pendekatan : Behaviour Tree (satu algoritma, satu implementasi)
Nama       : Ahmad Faishal Baihaqi
NIM        : 20240801192
Program    : Ilmu Komputer

Ketentuan tugas: seluruh mekanisme pengambilan keputusan dibuat sendiri dengan
Python, tanpa library khusus decision-making. Satu-satunya modul yang dipakai
adalah random (bawaan Python) untuk menggerakkan simulasi lingkungan.

Kebutuhan NPC dipetakan ke cabang-cabang pohon, berurutan menurut prioritas:
  1. bertahan hidup   -> kabur / memakai medkit saat HP kritis
  2. bertahan hidup   -> makan / mencari makan saat kelaparan kritis
  3. menghadapi musuh -> serang, dekati, atau buat amunisi lalu berlindung
  4. kelola sumber daya -> makan bekal / foraging saat lapar
  5. perilaku bawaan  -> patroli (regenerasi HP saat kondisi aman)

Node Task dipakai untuk aksi yang memakan waktu: memakai medkit butuh 2 tick,
sehingga tick pertama mengembalikan status RUNNING dan aksinya baru tuntas
(SUCCESS) pada tick berikutnya. Status RUNNING inilah yang tidak dimiliki
decision tree, karena decision tree selalu memutuskan ulang dari nol setiap tick.
"""

import random

# ---------------------------------------------------------------------------
# 1. Kerangka Behaviour Tree
#    Setiap node mengembalikan salah satu status:
#      SUCCESS, FAILURE, RUNNING
#    Selector : coba anak berurutan, berhenti pada anak pertama yang tidak gagal.
#    Sequence : jalankan anak berurutan, berhenti pada anak pertama yang gagal.
# ---------------------------------------------------------------------------
SUCCESS, FAILURE, RUNNING = "SUCCESS", "FAILURE", "RUNNING"


class Node:
    def __init__(self, name):
        self.name = name

    def tick(self, bb):
        raise NotImplementedError

    def __repr__(self):
        return f"<{type(self).__name__}:{self.name}>"

    @staticmethod
    def _enter(bb, name):
        """Catat node saat mulai dievaluasi dan kembalikan indeksnya, supaya
        jejak terbaca dari akar ke daun (urutan evaluasi sebenarnya)."""
        bb["trace"].append(name)
        return len(bb["trace"]) - 1

    @staticmethod
    def _exit(bb, idx, name, status):
        """Tandai node yang gagal; dipakai untuk menjelaskan mengapa sebuah
        cabang dilewati dan keputusan berpindah ke alternatif berikutnya."""
        if status == FAILURE:
            bb["trace"][idx] = name + " [gagal]"
        return status


class Sequence(Node):
    """Anak dijalankan berurutan; berhenti pada anak pertama yang gagal."""

    def __init__(self, name, children):
        super().__init__(name)
        self.children = children

    def tick(self, bb):
        idx = self._enter(bb, self.name)
        status = SUCCESS
        for child in self.children:
            status = child.tick(bb)
            if status != SUCCESS:
                break
        return self._exit(bb, idx, self.name, status)


class Selector(Node):
    """Anak dicoba berurutan; berhenti pada anak pertama yang tidak gagal."""

    def __init__(self, name, children):
        super().__init__(name)
        self.children = children

    def tick(self, bb):
        idx = self._enter(bb, self.name)
        status = FAILURE
        for child in self.children:
            status = child.tick(bb)
            if status != FAILURE:
                break
        return self._exit(bb, idx, self.name, status)


class Condition(Node):
    """Daun pemeriksa kondisi: hanya membaca blackboard, tidak mengubah dunia."""

    def __init__(self, name, predicate):
        super().__init__(name)
        self.predicate = predicate

    def tick(self, bb):
        idx = self._enter(bb, self.name)
        status = SUCCESS if self.predicate(bb) else FAILURE
        return self._exit(bb, idx, self.name, status)


class Action(Node):
    """Daun pelaksana tindakan: SUCCESS bila berhasil, FAILURE bila prasyarat
    tidak terpenuhi (misalnya bahan untuk membuat amunisi tidak cukup)."""

    def __init__(self, name, effect):
        super().__init__(name)
        self.effect = effect

    def tick(self, bb):
        idx = self._enter(bb, self.name)
        status = SUCCESS if self.effect(bb) else FAILURE
        if status == SUCCESS:
            bb["action"] = self.name      # aksi terakhir yang benar-benar dieksekusi
        return self._exit(bb, idx, self.name, status)


class Task(Node):
    """Aksi berdurasi: butuh beberapa tick sebelum SUCCESS, sehingga node ini
    mengembalikan RUNNING lebih dulu.

    Inilah yang membedakan behaviour tree dari decision tree pada tugas ini:
    satu keputusan dapat berlangsung lebih dari satu tick. Memakai medkit
    butuh waktu, jadi selama durasi berjalan cabang lain belum dievaluasi.
    """

    def __init__(self, name, effect, duration=2):
        super().__init__(name)
        self.effect = effect
        self.duration = duration
        self.progress = 0

    def tick(self, bb):
        idx = self._enter(bb, self.name)
        self.progress += 1
        if self.progress < self.duration:
            bb["pending"] = f"{self.name} ({self.progress}/{self.duration})"
            return self._exit(bb, idx, self.name, RUNNING)
        self.progress = 0
        status = SUCCESS if self.effect(bb) else FAILURE
        if status == SUCCESS:
            bb["action"] = self.name
        return self._exit(bb, idx, self.name, status)


# ---------------------------------------------------------------------------
# 2. Dunia simulasi: status NPC dan perubahan lingkungan
# ---------------------------------------------------------------------------
class World:
    def __init__(self, seed=7):
        self.rng = random.Random(seed)
        self.health = 60
        self.ammo = 10
        self.medkit = 2
        self.ration = 3
        self.wood = 4
        self.hunger = 40          # 0..100, makin besar makin lapar
        self.enemy_visible = True
        self.enemy_hp = 100
        self.distance = 12.0      # meter
        self.in_cover = False
        self.kills = 0
        self.damage_taken = 0

    # ---- aksi yang dapat dipilih pohon ----
    def attack(self, bb):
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

    def approach(self, bb):
        self.in_cover = False
        self.distance = max(2.0, self.distance - 4.0)
        return True

    def take_cover(self, bb):
        self.in_cover = True
        return True

    def retreat(self, bb):
        self.in_cover = False
        self.distance = min(20.0, self.distance + 5.0)
        return True

    def heal(self, bb):
        if self.medkit <= 0:
            return False
        self.medkit -= 1
        self.health = min(100, self.health + 35)
        return True

    def eat(self, bb):
        if self.ration <= 0:
            return False
        self.ration -= 1
        self.hunger = max(0, self.hunger - 45)
        return True

    def forage(self, bb):
        self.in_cover = False
        self.ration += 1
        self.wood += 2
        return True

    def restock_ammo(self, bb):
        if self.wood < 3:
            return False
        self.wood -= 3
        self.ammo += 5
        return True

    def patrol(self, bb):
        self.in_cover = False
        self.health = min(100, self.health + 3)
        return True

    # ---- lingkungan berubah setiap tick ----
    def step_environment(self):
        self.hunger = min(100, self.hunger + 5)

        if self.enemy_visible:
            self.distance = min(20.0, max(2.0, self.distance + self.rng.choice([-3.0, -2.0, 0.0, 2.0])))
            if self.distance <= 10.0:
                hit = 3 if self.in_cover else 8
                self.health -= hit
                self.damage_taken += hit
        else:
            if self.rng.random() < 0.4:        # musuh baru muncul
                self.enemy_visible = True
                self.distance = self.rng.choice([9.0, 12.0, 15.0])

        if self.hunger >= 90:                  # kelaparan menggerus HP
            self.health -= 4
            self.damage_taken += 4

        self.health = max(0, self.health)


# ---------------------------------------------------------------------------
# 3. Struktur pohon perilaku NPC
# ---------------------------------------------------------------------------
def build_tree():
    # 1. HP kritis -> pakai medkit; bila tidak punya, mundur
    hp_kritis = Sequence("1. HP kritis (<25)", [
        Condition("HP < 25", lambda bb: bb["w"].health < 25),
        Selector("Cara bertahan", [
            Sequence("Pakai medkit", [
                Condition("Medkit tersedia", lambda bb: bb["w"].medkit > 0),
                Task("HEAL", lambda bb: bb["w"].heal(bb), duration=2),
            ]),
            Action("RETREAT", lambda bb: bb["w"].retreat(bb)),
        ]),
    ])

    # 2. Kelaparan kritis -> makan; bila bekal habis, foraging
    lapar_kritis = Sequence("2. Kelaparan kritis (>=85)", [
        Condition("Lapar >= 85", lambda bb: bb["w"].hunger >= 85),
        Selector("Cara mengatasi lapar", [
            Sequence("Makan bekal", [
                Condition("Bekal tersedia", lambda bb: bb["w"].ration > 0),
                Action("EAT", lambda bb: bb["w"].eat(bb)),
            ]),
            Action("FORAGE", lambda bb: bb["w"].forage(bb)),
        ]),
    ])

    # 3. Menghadapi musuh
    tempur = Sequence("3. Hadapi musuh", [
        Condition("Musuh terlihat", lambda bb: bb["w"].enemy_visible),
        Selector("Respon tempur", [
            Sequence("Serang", [
                Condition("Ada amunisi", lambda bb: bb["w"].ammo > 0),
                Condition("Jarak <= 8 m", lambda bb: bb["w"].distance <= 8.0),
                Action("ATTACK", lambda bb: bb["w"].attack(bb)),
            ]),
            Sequence("Dekati musuh", [
                Condition("Ada amunisi", lambda bb: bb["w"].ammo > 0),
                Action("APPROACH", lambda bb: bb["w"].approach(bb)),
            ]),
            Sequence("Buat amunisi lalu berlindung", [
                Condition("Kayu >= 3", lambda bb: bb["w"].wood >= 3),
                Action("RESTOCK_AMMO", lambda bb: bb["w"].restock_ammo(bb)),
                Action("TAKE_COVER", lambda bb: bb["w"].take_cover(bb)),
            ]),
            Action("TAKE_COVER", lambda bb: bb["w"].take_cover(bb)),
        ]),
    ])

    # 4. Kebutuhan makan biasa saat kondisi tidak mendesak
    sumber_daya = Sequence("4. Kelola sumber daya", [
        Condition("Lapar >= 60", lambda bb: bb["w"].hunger >= 60),
        Selector("Cara memenuhi kebutuhan", [
            Sequence("Makan bekal", [
                Condition("Bekal tersedia", lambda bb: bb["w"].ration > 0),
                Action("EAT", lambda bb: bb["w"].eat(bb)),
            ]),
            Action("FORAGE", lambda bb: bb["w"].forage(bb)),
        ]),
    ])

    # 5. Amunisi menipis saat aman
    amunisi = Sequence("5. Amunisi menipis (<5)", [
        Condition("Amunisi < 5", lambda bb: bb["w"].ammo < 5),
        Action("RESTOCK_AMMO", lambda bb: bb["w"].restock_ammo(bb)),
    ])

    # 6. Perilaku bawaan
    patroli = Action("PATROL", lambda bb: bb["w"].patrol(bb))

    return Selector("ROOT", [hp_kritis, lapar_kritis, tempur, sumber_daya, amunisi, patroli])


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
        # kondisi saat keputusan diambil (sebelum aksi mengubah dunia)
        state = (world.health, world.ammo, world.medkit, world.ration,
                 world.wood, world.hunger, world.enemy_visible, world.distance)

        bb = {"w": world, "trace": [], "action": None, "pending": None}
        status = tree.tick(bb)
        # Saat sebuah Task masih RUNNING, belum ada aksi baru yang tuntas;
        # yang ditampilkan adalah aksi yang sedang berjalan.
        chosen = bb["action"] or (f"{bb['pending']} RUNNING" if bb["pending"] else None)
        decisions.append(chosen)

        hp, ammo, medkit, ration, wood, hunger, enemy, dist = state
        print(f"Tick {t:>2} | HP {hp:>3} | Ammo {ammo:>2} | Medkit {medkit} | Bekal {ration} | "
              f"Kayu {wood:>2} | Lapar {hunger:>3} | "
              f"Musuh {'ya   ' if enemy else 'tidak'} @{dist:>4.1f} m -> {chosen}  [{status}]")
        print(f"         jejak: {' > '.join(bb['trace'])}")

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
    print(f"Sisa amunisi/bekal/kayu/medkit: "
          f"{world.ammo}/{world.ration}/{world.wood}/{world.medkit}")

    histogram = {}
    for d in decisions:
        histogram[d] = histogram.get(d, 0) + 1
    print("Frekuensi keputusan:", ", ".join(f"{k}={v}" for k, v in sorted(histogram.items())))
    return decisions


if __name__ == "__main__":
    print("Simulasi NPC survival game dengan Behaviour Tree (20 tick)\n")
    simulate(ticks=20, seed=7)

    # Skenario kedua: persediaan habis, untuk menunjukkan cabang cadangan
    # (FORAGE saat bekal kosong dan TAKE_COVER saat amunisi serta kayu habis).
    print("\n" + "=" * 78)
    darurat = World(seed=11)
    darurat.medkit = 0
    darurat.ration = 0
    darurat.ammo = 0
    darurat.wood = 0
    darurat.hunger = 88
    darurat.health = 70
    simulate(ticks=10, world=darurat,
             label="Skenario darurat: medkit, bekal, amunisi, dan kayu habis (10 tick)")
