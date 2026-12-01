"""Spectral class -> resource group, and class-typical bulk density estimates."""
from __future__ import annotations

CARBONACEOUS = {"C", "Cb", "Cg", "Cgh", "Ch", "B", "F", "G"}
PRIMITIVE = {"D", "P", "T"}
METAL = {"M"}
X_AMBIGUOUS = {"X", "Xc", "Xk"}
STONY = {"S", "Sa", "Sq", "Sr", "Sk", "Sl", "Sv", "K", "L", "Ld", "Q", "A", "O", "R"}
ENSTATITE = {"Xe", "E"}
BASALTIC = {"V"}

_GROUPS = [("carbonaceous", CARBONACEOUS), ("metal", METAL), ("primitive", PRIMITIVE),
           ("x_ambiguous", X_AMBIGUOUS), ("stony", STONY), ("enstatite", ENSTATITE),
           ("basaltic", BASALTIC)]


def normalise(cls: str | None) -> str | None:
    """Strip uncertainty marks (':' '*'); None for empty."""
    if not cls:
        return None
    c = cls.strip().rstrip(":*").strip()
    return c or None


def group_of(cls: str | None) -> str | None:
    """Resource group for an exact taxonomic class, else None.
    Compound/ambiguous classes (e.g. 'CSU') are deliberately NOT resolved."""
    c = normalise(cls)
    if c is None:
        return None
    for name, members in _GROUPS:
        if c in members:
            return name
    return None


# Carry (2012) Planet. Space Sci. 73, 98, Table 3, rho_50 column (densities from
# estimates better than 50% precision), classes with >= 3 such estimates.
# (g/cm3, 1-sigma scatter, N). Same paper notes NEAs average lower (~1.2) than MBAs.
CARRY_2012 = {
    "S": (2.70, 0.69, 28), "Sq": (2.78, 0.81, 4), "B": (2.15, 0.74, 4),
    "C": (1.41, 0.69, 19), "Cb": (1.43, 0.74, 6), "Ch": (1.70, 1.10, 27),
    "X": (1.99, 0.99, 15), "Xc": (4.63, 0.76, 3), "Xk": (3.79, 1.18, 9), "L": (3.22, 0.97, 3),
    "V": (1.93, 1.07, 3),
}
CARRY_URL = "https://arxiv.org/abs/1203.4336"


def density_estimate(cls: str | None):
    """(rho, sigma, n) class-typical bulk density or None. An ESTIMATE, not a measurement."""
    c = normalise(cls)
    return CARRY_2012.get(c) if c else None
