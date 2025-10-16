"""
protocole de messages SPADE pour la négociation.
Définit les schémas de messages, les performatives et la sérialisation.
"""

import json
from typing import Dict, Any, Optional

# Performatives (style FIPA)
PERFORMATIVE_OFFRE = "offre"
PERFORMATIVE_ACCEPTER = "accepter"
PERFORMATIVE_REJETER = "rejeter"
PERFORMATIVE_CONTRE_OFFRE = "contre_offre"
PERFORMATIVE_FIN = "fin"

# Rôles
ROLE_ACHETEUR = "acheteur"
ROLE_VENDEUR = "vendeur"


class MessageNegociation:
    """Encapsule un message de négociation."""
    
    def __init__(
        self,
        performative: str,
        role: str,
        prix: Optional[float] = None,
        num_tour: int = 0,
        metadonnees: Optional[Dict[str, Any]] = None
    ):
        """
        Initialise un message de négociation.
        
        Args:
            performative: Type de message (offre, accepter, rejeter, contre_offre, fin)
            role: Rôle de l'émetteur (acheteur ou vendeur)
            prix: Prix proposé (si applicable)
            num_tour: Numéro du tour actuel
            metadonnees: Métadonnées supplémentaires
        """
        self.performative = performative
        self.role = role
        self.prix = prix
        self.num_tour = num_tour
        self.metadonnees = metadonnees or {}
    
    def vers_json(self) -> str:
        """
        Sérialise le message en JSON.
        
        Returns:
            Chaîne JSON représentant le message
        """
        contenu = {
            "performative": self.performative,
            "role": self.role,
            "prix": self.prix,
            "tour": self.num_tour,
            "metadonnees": self.metadonnees
        }
        return json.dumps(contenu)
    
    @staticmethod
    def depuis_json(chaine_json: str) -> 'MessageNegociation':
        """
        Désérialise un message depuis JSON.
        
        Args:
            chaine_json: Chaîne JSON
        
        Returns:
            Instance de MessageNegociation
        """
        contenu = json.loads(chaine_json)
        return MessageNegociation(
            performative=contenu.get("performative"),
            role=contenu.get("role"),
            prix=contenu.get("prix"),
            num_tour=contenu.get("tour", 0),
            metadonnees=contenu.get("metadonnees", {})
        )
    
    def obtenir_metadonnees_spade(self) -> Dict[str, str]:
        """
        Obtient le dictionnaire de métadonnées pour Message SPADE.
        
        Returns:
            Dict avec performative et role
        """
        return {
            "performative": self.performative,
            "role": self.role
        }


def creer_message_offre(role: str, prix: float, num_tour: int) -> MessageNegociation:
    """
    Crée un message d'offre.
    
    Args:
        role: Rôle de l'émetteur
        prix: Prix offert
        num_tour: Tour actuel
    
    Returns:
        Instance de MessageNegociation
    """
    return MessageNegociation(
        performative=PERFORMATIVE_OFFRE,
        role=role,
        prix=prix,
        num_tour=num_tour
    )


def creer_message_contre_offre(role: str, prix: float, num_tour: int) -> MessageNegociation:
    """
    Crée un message de contre-offre.
    
    Args:
        role: Rôle de l'émetteur
        prix: Prix de la contre-offre
        num_tour: Tour actuel
    
    Returns:
        Instance de MessageNegociation
    """
    return MessageNegociation(
        performative=PERFORMATIVE_CONTRE_OFFRE,
        role=role,
        prix=prix,
        num_tour=num_tour
    )


def creer_message_accepter(role: str, prix: float, num_tour: int) -> MessageNegociation:
    """
    Crée un message d'acceptation.
    
    Args:
        role: Rôle de l'émetteur
        prix: Prix accepté
        num_tour: Tour actuel
    
    Returns:
        Instance de MessageNegociation
    """
    return MessageNegociation(
        performative=PERFORMATIVE_ACCEPTER,
        role=role,
        prix=prix,
        num_tour=num_tour
    )


def creer_message_rejeter(role: str, num_tour: int) -> MessageNegociation:
    """
    Crée un message de rejet.
    
    Args:
        role: Rôle de l'émetteur
        num_tour: Tour actuel
    
    Returns:
        Instance de MessageNegociation
    """
    return MessageNegociation(
        performative=PERFORMATIVE_REJETER,
        role=role,
        num_tour=num_tour
    )


def creer_message_fin(role: str, num_tour: int, raison: str = "deadline") -> MessageNegociation:
    """
    Crée un message de fin.
    
    Args:
        role: Rôle de l'émetteur
        num_tour: Tour actuel
        raison: Raison de la terminaison
    
    Returns:
        Instance de MessageNegociation
    """
    return MessageNegociation(
        performative=PERFORMATIVE_FIN,
        role=role,
        num_tour=num_tour,
        metadonnees={"raison": raison}
    )