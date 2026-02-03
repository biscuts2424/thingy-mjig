"""Simple life simulator with humans, animals, towns, and wars."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from random import Random
from typing import Dict, List, Optional


class SettlementType(str, Enum):
    VILLAGE = "village"
    TOWN = "town"
    CITY = "city"


class RelationshipStatus(str, Enum):
    FRIENDLY = "friendly"
    NEUTRAL = "neutral"
    HOSTILE = "hostile"
    AT_WAR = "at war"


@dataclass
class Weapon:
    name: str
    power: int
    durability: int

    def wear(self) -> None:
        self.durability = max(0, self.durability - 1)

    @property
    def is_broken(self) -> bool:
        return self.durability == 0


@dataclass
class Human:
    name: str
    age: int
    strength: int
    diplomacy: int
    crafting: int
    weapons: List[Weapon] = field(default_factory=list)
    home: Optional["Town"] = None

    def effective_power(self) -> int:
        weapon_bonus = sum(weapon.power for weapon in self.weapons if not weapon.is_broken)
        return self.strength + weapon_bonus

    def craft_weapon(self, rng: Random) -> Optional[Weapon]:
        if self.crafting < 4:
            return None
        weapon_types = [
            ("spear", 2, 6),
            ("axe", 3, 5),
            ("bow", 2, 4),
            ("sword", 4, 5),
        ]
        name, power, durability = rng.choice(weapon_types)
        quality_bonus = rng.randint(0, max(0, self.crafting - 4))
        weapon = Weapon(name=name, power=power + quality_bonus, durability=durability + quality_bonus)
        self.weapons.append(weapon)
        return weapon

    def age_one_year(self) -> None:
        self.age += 1
        if self.age > 50:
            self.strength = max(1, self.strength - 1)


@dataclass
class Animal:
    species: str
    population: int
    temperament: int

    def reproduce(self, rng: Random) -> None:
        growth = rng.randint(0, max(1, self.population // 4))
        self.population += growth

    def hunted(self, amount: int) -> None:
        self.population = max(0, self.population - amount)


@dataclass
class Town:
    name: str
    settlement_type: SettlementType
    population: List[Human]
    food_stores: int
    defense: int
    animals: List[Animal]
    resources: Dict[str, int]
    relationships: Dict[str, RelationshipStatus] = field(default_factory=dict)
    reputation: int = 0

    def total_power(self) -> int:
        return sum(human.effective_power() for human in self.population) + self.defense

    def food_consumption(self) -> int:
        return len(self.population) * 2

    def harvest(self, rng: Random) -> None:
        base = rng.randint(5, 15) + len(self.population)
        self.food_stores += base + self.resources.get("farmland", 0)

    def build(self, rng: Random) -> Optional[str]:
        if self.resources.get("wood", 0) < 5:
            return None
        project = rng.choice(["homes", "walls", "workshop", "market"])
        self.resources["wood"] -= 5
        if project == "walls":
            self.defense += rng.randint(1, 3)
        elif project == "homes":
            self.reputation += 1
        elif project == "workshop":
            self.resources["tools"] = self.resources.get("tools", 0) + 2
        elif project == "market":
            self.reputation += 2
        return project

    def forage_and_hunt(self, rng: Random) -> int:
        if not self.animals:
            return 0
        animal = rng.choice(self.animals)
        hunted = rng.randint(0, max(1, animal.population // 6))
        animal.hunted(hunted)
        self.food_stores += hunted
        return hunted

    def update_relationship(self, other: "Town", change: int) -> RelationshipStatus:
        current = self.relationships.get(other.name, RelationshipStatus.NEUTRAL)
        score = {RelationshipStatus.FRIENDLY: 2, RelationshipStatus.NEUTRAL: 0, RelationshipStatus.HOSTILE: -2, RelationshipStatus.AT_WAR: -4}[current]
        score += change
        if score >= 2:
            status = RelationshipStatus.FRIENDLY
        elif score <= -3:
            status = RelationshipStatus.AT_WAR
        elif score <= -1:
            status = RelationshipStatus.HOSTILE
        else:
            status = RelationshipStatus.NEUTRAL
        self.relationships[other.name] = status
        return status


@dataclass
class World:
    towns: List[Town]
    rng: Random
    year: int = 0

    def step(self) -> List[str]:
        events: List[str] = []
        self.year += 1
        for town in self.towns:
            town.harvest(self.rng)
            hunted = town.forage_and_hunt(self.rng)
            if hunted:
                events.append(f"{town.name} hunted {hunted} animals.")
            project = town.build(self.rng)
            if project:
                events.append(f"{town.name} built {project}.")
            for human in town.population:
                if self.rng.random() < 0.3:
                    weapon = human.craft_weapon(self.rng)
                    if weapon:
                        events.append(f"{human.name} forged a {weapon.name} in {town.name}.")
                human.age_one_year()
            self._consume_food(town, events)
        events.extend(self._diplomacy_and_conflict())
        return events

    def _consume_food(self, town: Town, events: List[str]) -> None:
        consumption = town.food_consumption()
        if town.food_stores >= consumption:
            town.food_stores -= consumption
            return
        shortage = consumption - town.food_stores
        town.food_stores = 0
        losses = min(len(town.population), max(1, shortage // 2))
        if losses:
            town.population = town.population[:-losses]
            events.append(f"{town.name} lost {losses} people to famine.")

    def _diplomacy_and_conflict(self) -> List[str]:
        events: List[str] = []
        for idx, town in enumerate(self.towns):
            for other in self.towns[idx + 1 :]:
                change = self.rng.choice([-1, 0, 1])
                if town.reputation > other.reputation:
                    change += 1
                status = town.update_relationship(other, change)
                other.update_relationship(town, change)
                if status == RelationshipStatus.HOSTILE and self.rng.random() < 0.2:
                    events.extend(self._declare_war(town, other))
                if status == RelationshipStatus.AT_WAR and self.rng.random() < 0.5:
                    events.extend(self._battle(town, other))
        return events

    def _declare_war(self, attacker: Town, defender: Town) -> List[str]:
        attacker.relationships[defender.name] = RelationshipStatus.AT_WAR
        defender.relationships[attacker.name] = RelationshipStatus.AT_WAR
        return [f"{attacker.name} declared war on {defender.name}!"]

    def _battle(self, attacker: Town, defender: Town) -> List[str]:
        events: List[str] = []
        attack_power = attacker.total_power() + self.rng.randint(-5, 5)
        defense_power = defender.total_power() + self.rng.randint(-5, 5)
        if attack_power > defense_power:
            losses = max(1, defense_power // 10)
            defender.population = defender.population[:-losses] if defender.population else defender.population
            attacker.reputation += 2
            defender.reputation = max(-5, defender.reputation - 2)
            events.append(f"{attacker.name} won a battle against {defender.name} and seized supplies.")
            attacker.food_stores += max(0, defender.food_stores // 3)
            defender.food_stores = max(0, defender.food_stores - defender.food_stores // 3)
        else:
            losses = max(1, attack_power // 12)
            attacker.population = attacker.population[:-losses] if attacker.population else attacker.population
            defender.reputation += 1
            events.append(f"{defender.name} defended successfully against {attacker.name}.")
        return events


def seed_world(rng: Random) -> World:
    animals = [
        Animal("deer", population=30, temperament=2),
        Animal("boar", population=15, temperament=4),
        Animal("wolves", population=8, temperament=5),
    ]
    towns = []
    settlement_types = [SettlementType.VILLAGE, SettlementType.TOWN, SettlementType.CITY]
    for idx, name in enumerate(["Oakridge", "Rivergate", "Sunspire"]):
        population = [
            Human(
                name=f"{name[:2]}-{i}",
                age=rng.randint(16, 45),
                strength=rng.randint(3, 8),
                diplomacy=rng.randint(2, 7),
                crafting=rng.randint(2, 7),
            )
            for i in range(rng.randint(8, 14))
        ]
        town = Town(
            name=name,
            settlement_type=settlement_types[idx],
            population=population,
            food_stores=rng.randint(40, 80),
            defense=rng.randint(5, 12),
            animals=[Animal(animal.species, animal.population, animal.temperament) for animal in animals],
            resources={"wood": rng.randint(8, 15), "farmland": rng.randint(4, 10)},
        )
        for human in population:
            human.home = town
        towns.append(town)
    return World(towns=towns, rng=rng)


def simulate(years: int = 10, seed: int = 42) -> None:
    rng = Random(seed)
    world = seed_world(rng)
    for _ in range(years):
        events = world.step()
        print(f"Year {world.year}:")
        for event in events[:12]:
            print(f" - {event}")
        if len(events) > 12:
            print(f" - ...and {len(events) - 12} more events.")
        for town in world.towns:
            relation = ", ".join(
                f"{name}:{status.value}" for name, status in sorted(town.relationships.items())
            )
            print(
                f"   {town.name} ({town.settlement_type.value}) pop={len(town.population)} "
                f"food={town.food_stores} defense={town.defense} relations=[{relation}]"
            )
        print()


if __name__ == "__main__":
    simulate()
