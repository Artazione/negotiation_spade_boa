"""
Utilitaires pour le domaine de négociation de livres.
Gère les contraintes de prix, les utilités et la logique du domaine.
"""

from typing import Tuple


def calculer_utilite_acheteur(prix: float, v_b: float, c_s: float) -> float:
    """
    Calcule l'utilité normalisée de l'acheteur [0,1].
    
    Args:
        prix: Prix négocié
        v_b: Valorisation de l'acheteur
        c_s: Coût du vendeur
    
    Returns:
        Utilité normalisée pour l'acheteur
    """
    if v_b <= c_s:
        return 0.0
    return max(0.0, (v_b - prix) / (v_b - c_s + 1e-9))


def calculer_utilite_vendeur(prix: float, v_b: float, c_s: float) -> float:
    """
    Calcule l'utilité normalisée du vendeur [0,1].
    
    Args:
        prix: Prix négocié
        v_b: Valorisation de l'acheteur
        c_s: Coût du vendeur
    
    Returns:
        Utilité normalisée pour le vendeur
    """
    if v_b <= c_s:
        return 0.0
    return max(0.0, (prix - c_s) / (v_b - c_s + 1e-9))


def accord_possible(v_b: float, c_s: float) -> bool:
    """
    Vérifie si un accord mutuellement bénéfique est possible.
    
    Args:
        v_b: Valorisation de l'acheteur
        c_s: Coût du vendeur
    
    Returns:
        True si v_b >= c_s (zone d'accord possible existe)
    """
    return v_b >= c_s


def borner_prix(prix: float, p_min: float, p_max: float) -> float:
    """
    Borne le prix dans les limites.
    
    Args:
        prix: Prix à borner
        p_min: Prix minimum
        p_max: Prix maximum
    
    Returns:
        Prix borné
    """
    return max(p_min, min(p_max, prix))


def est_acceptable(prix: float, role: str, v_b: float, c_s: float) -> bool:
    """
    Vérifie si un prix est acceptable pour un rôle donné.
    
    Args:
        prix: Prix proposé
        role: 'acheteur' ou 'vendeur'
        v_b: Valorisation de l'acheteur
        c_s: Coût du vendeur
    
    Returns:
        True si le prix est acceptable
    """
    if role == "acheteur":
        return prix <= v_b
    elif role == "vendeur":
        return prix >= c_s
    return False


class DomaineNegociation:
    """Encapsule tous les paramètres du domaine pour une négociation."""
    
    def __init__(self, v_b: float, c_s: float, p_min: float, p_max: float, deadline: int):
        """
        Initialise le domaine de négociation.
        
        Args:
            v_b: Valorisation de l'acheteur
            c_s: Coût du vendeur
            p_min: Prix minimum
            p_max: Prix maximum
            deadline: Nombre maximum de tours
        """
        self.v_b = v_b
        self.c_s = c_s
        self.p_min = p_min
        self.p_max = p_max
        self.deadline = deadline
        
    def obtenir_zone_accord(self) -> Tuple[float, float]:
        """
        Obtient la zone d'accord possible (ZOPA).
        
        Returns:
            Tuple (borne_inferieure, borne_superieure)
        """
        return (max(self.c_s, self.p_min), min(self.v_b, self.p_max))
    
    def est_accord_valide(self, prix: float) -> bool:
        """
        Vérifie si le prix résulte en un accord valide pour les deux parties.
        
        Args:
            prix: Prix proposé
        
        Returns:
            True si les deux parties bénéficient
        """
        return self.c_s <= prix <= self.v_b