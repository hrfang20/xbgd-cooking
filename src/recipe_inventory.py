"""Inventory allocation for recipe slots. Each owned unit is used at most once."""
from __future__ import annotations

from dataclasses import dataclass

from data_loader import Catalog
from inventory import Inventory
from recipe_loader import Recipe
from text_utils import to_simplified


@dataclass(frozen=True)
class SlotStatus:
    available: int
    allocated: bool
    special: bool = False


@dataclass(frozen=True)
class RecipeStatus:
    enough: bool
    slots: tuple[SlotStatus, ...]


def check_recipe(recipe: Recipe, catalog: Catalog, inventory: Inventory) -> RecipeStatus:
    owned = {}
    candidates = []
    for material in catalog.materials:
        for variant in material.variants:
            count = inventory.count(material.id, variant.id)
            if count:
                owned[variant.id] = count
    for slot in recipe.slots:
        if slot.name.startswith("任意") or slot.name in {"配方不明", "素食/荤菜"}:
            candidates.append(None)
            continue
        name = to_simplified(slot.name)
        aliases = {"鱼类": "鱼", "虾类": "虾", "蟹类": "蟹", "蘑菇": "菇类",
                   "水果/鲜花": "水果/鲜花", "菠萝": "菠萝"}
        name = aliases.get(name, name)
        matches = []
        for material in catalog.materials:
            for variant in material.variants:
                if variant.id not in owned:
                    continue
                names = {material.name, variant.name, *material.aliases, *variant.source_names}
                conditions = {entry.condition for entry in variant.recipe_slots}
                union_match = name == "水果/鲜花" and material.primary_category in {"水果", "鲜花"}
                if name not in names and name not in conditions and name not in material.kinds and not union_match:
                    continue
                if slot.quality_key and variant.quality != slot.quality_key:
                    continue
                if slot.color_key and slot.color_key not in variant.colors:
                    continue
                matches.append(variant.id)
        candidates.append(tuple(matches))
    # Constrained slots first; augmenting paths can replace earlier allocations.
    ordered = sorted((i for i, c in enumerate(candidates) if c is not None), key=lambda i: len(candidates[i]))
    allocation = {}

    def assign(index, visited):
        for key in candidates[index]:
            if key in visited:
                continue
            visited.add(key)
            assigned = allocation.setdefault(key, [])
            if len(assigned) < owned[key]:
                assigned.append(index)
                return True
            for previous in tuple(assigned):
                if assign(previous, visited):
                    assigned.remove(previous)
                    assigned.append(index)
                    return True
        return False

    allocated = set()
    for index in ordered:
        if assign(index, set()):
            allocated.add(index)
    # Use final assignment, since an augmenting path may have reassigned slots.
    allocated = {index for indices in allocation.values() for index in indices}
    statuses = tuple(SlotStatus(0, False, True) if c is None else
                     SlotStatus(sum(owned[k] for k in c), i in allocated)
                     for i, c in enumerate(candidates))
    return RecipeStatus(len(allocated) == len(candidates) and all(c is not None for c in candidates), statuses)
