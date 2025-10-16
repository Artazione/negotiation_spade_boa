"""
Script principal pour exécuter un duel de négociation entre agents acheteur et vendeur.
"""

import argparse
import asyncio
import json
import os
import random
import sys
import numpy as np
from typing import Dict, Any
from dotenv import load_dotenv

from agents import AgentNegociation, ROLE_ACHETEUR, ROLE_VENDEUR
from domain import calculer_utilite_acheteur, calculer_utilite_vendeur


def charger_scenario(spec_scenario: str) -> Dict[str, Any]:
    """
    Charge un scénario depuis un fichier JSON.
    
    Args:
        spec_scenario: Format 'fichier.json:id_scenario'
    
    Returns:
        Dictionnaire du scénario
    """
    parties = spec_scenario.split(":")
    if len(parties) != 2:
        raise ValueError("Le format du scénario doit être 'fichier.json:id'")
    
    chemin_fichier, id_scenario = parties
    
    if not os.path.exists(chemin_fichier):
        raise FileNotFoundError(f"Fichier de scénario introuvable : {chemin_fichier}")
    
    with open(chemin_fichier, 'r', encoding='utf-8') as f:
        scenarios = json.load(f)
    
    if id_scenario not in scenarios:
        raise ValueError(f"Scénario '{id_scenario}' introuvable dans {chemin_fichier}")
    
    scenario = scenarios[id_scenario]
    print(f"Scénario chargé '{id_scenario}': {scenario.get('description', 'N/A')}")
    return scenario


def valider_strategie(strategie: str) -> str:
    """
    Valide le nom de la stratégie.
    
    Args:
        strategie: Nom de la stratégie
    
    Returns:
        Nom de stratégie validé
    """
    valides = ["random", "careful", "imitating", "adaptive"]
    if strategie not in valides:
        raise ValueError(f"Stratégie invalide '{strategie}'. Doit être parmi : {valides}")
    return strategie


async def executer_negociation(
    jid_acheteur: str,
    pass_acheteur: str,
    jid_vendeur: str,
    pass_vendeur: str,
    strategie_acheteur: str,
    strategie_vendeur: str,
    domaine: Dict[str, Any],
    timeout: int = 120
) -> Dict[str, Any]:
    """
    Exécute une négociation entre acheteur et vendeur.
    
    Args:
        jid_acheteur: JID de l'acheteur
        pass_acheteur: Mot de passe de l'acheteur
        jid_vendeur: JID du vendeur
        pass_vendeur: Mot de passe du vendeur
        strategie_acheteur: Stratégie de l'acheteur
        strategie_vendeur: Stratégie du vendeur
        domaine: Paramètres du domaine
        timeout: Temps max de négociation en secondes
    
    Returns:
        Dictionnaire de résultats
    """
    print("\n" + "="*60)
    print("DÉBUT DE LA NÉGOCIATION")
    print("="*60)
    print(f"Acheteur: {jid_acheteur} ({strategie_acheteur})")
    print(f"Vendeur: {jid_vendeur} ({strategie_vendeur})")
    print(f"Domaine: v_b=${domaine['v_b']:.2f}, c_s=${domaine['c_s']:.2f}")
    print(f"Plage de prix: [${domaine['p_min']:.2f}, ${domaine['p_max']:.2f}]")
    print(f"Deadline: {domaine['deadline']} tours")
    print("="*60 + "\n")
    
    # Créer les agents
    acheteur = AgentNegociation(
        jid=jid_acheteur,
        password=pass_acheteur,
        role=ROLE_ACHETEUR,
        strategie=strategie_acheteur,
        domaine=domaine,
        jid_adversaire=jid_vendeur
    )
    
    vendeur = AgentNegociation(
        jid=jid_vendeur,
        password=pass_vendeur,
        role=ROLE_VENDEUR,
        strategie=strategie_vendeur,
        domaine=domaine,
        jid_adversaire=jid_acheteur
    )
    
    # Démarrer les agents
    await acheteur.start()
    await vendeur.start()
    
    print("Agents démarrés, négociation en cours...\n")
    
    # Attendre la fin de la négociation
    temps_debut = asyncio.get_event_loop().time()
    while True:
        await asyncio.sleep(1)
        
        # Vérifier si les deux agents ont terminé
        acheteur_termine = acheteur.comportement and acheteur.comportement.negociation_terminee
        vendeur_termine = vendeur.comportement and vendeur.comportement.negociation_terminee
        
        if acheteur_termine and vendeur_termine:
            break
        
        # Vérifier le timeout
        temps_ecoule = asyncio.get_event_loop().time() - temps_debut
        if temps_ecoule > timeout:
            print(f"\nTimeout de la négociation après {timeout}s")
            break
    
    # Attendre un peu pour les messages finaux
    await asyncio.sleep(2)
    
    # Obtenir les résultats
    resultat_acheteur = acheteur.obtenir_resultat()
    resultat_vendeur = vendeur.obtenir_resultat()
    
    # Arrêter les agents
    await acheteur.stop()
    await vendeur.stop()
    
    # Compiler les résultats
    resultats = {
        "acheteur": resultat_acheteur,
        "vendeur": resultat_vendeur,
        "domaine": domaine
    }
    
    return resultats


def afficher_resultats(resultats: Dict[str, Any]):
    """
    Affiche les résultats de la négociation.
    
    Args:
        resultats: Dictionnaire de résultats
    """
    acheteur = resultats["acheteur"]
    vendeur = resultats["vendeur"]
    domaine = resultats["domaine"]
    
    print("\n" + "="*60)
    print("RÉSULTATS DE LA NÉGOCIATION")
    print("="*60)
    
    accord = acheteur["accord"] and vendeur["accord"]
    
    if accord:
        prix_final = acheteur["prix_final"]
        print(f"✓ ACCORD ATTEINT à ${prix_final:.2f}")
        print(f"  Tours: {max(acheteur['tours'], vendeur['tours'])}")
        print(f"  Utilité acheteur: {acheteur['utilite']:.3f}")
        print(f"  Utilité vendeur: {vendeur['utilite']:.3f}")
        print(f"  Utilité jointe: {acheteur['utilite'] + vendeur['utilite']:.3f}")
        
        # Vérifier si l'accord est dans la ZOPA
        if domaine["c_s"] <= prix_final <= domaine["v_b"]:
            print("  ✓ L'accord est dans la zone d'accord possible")
        else:
            print("  ✗ ATTENTION: Accord en dehors de la ZOPA!")
    else:
        print("✗ PAS D'ACCORD")
        print(f"  Tours: {max(acheteur.get('tours', 0), vendeur.get('tours', 0))}")
        print(f"  Raison: Deadline atteinte ou rejet")
    
    print("\nHistorique des prix:")
    print(f"  Offres acheteur: {[f'${p:.2f}' for p in acheteur.get('historique', [])]}")
    print(f"  Offres vendeur: {[f'${p:.2f}' for p in vendeur.get('historique', [])]}")
    
    print("="*60 + "\n")


def main():
    """Point d'entrée principal."""
    parser = argparse.ArgumentParser(description="Exécuter un duel de négociation SPADE")
    parser.add_argument("--vendeur", type=str, required=True,
                       help="Stratégie du vendeur (random, careful, imitating, adaptive)")
    parser.add_argument("--acheteur", type=str, required=True,
                       help="Stratégie de l'acheteur (random, careful, imitating, adaptive)")
    parser.add_argument("--scenario", type=str, required=True,
                       help="Fichier et ID du scénario (format: fichier.json:id)")
    parser.add_argument("--deadline", type=int, default=None,
                       help="Remplacer la deadline du scénario")
    parser.add_argument("--seed", type=int, default=None,
                       help="Graine aléatoire pour reproductibilité")
    parser.add_argument("--timeout", type=int, default=120,
                       help="Temps max de négociation en secondes")
    
    args = parser.parse_args()
    
    # Définir la graine aléatoire
    if args.seed is not None:
        random.seed(args.seed)
        np.random.seed(args.seed)
        print(f"Graine aléatoire définie à: {args.seed}")
    
    # Valider les stratégies
    try:
        strategie_acheteur = valider_strategie(args.acheteur)
        strategie_vendeur = valider_strategie(args.vendeur)
    except ValueError as e:
        print(f"Erreur: {e}")
        sys.exit(1)
    
    # Charger le scénario
    try:
        scenario = charger_scenario(args.scenario)
    except (ValueError, FileNotFoundError) as e:
        print(f"Erreur: {e}")
        sys.exit(1)
    
    # Remplacer la deadline si fournie
    if args.deadline is not None:
        scenario["deadline"] = args.deadline
        print(f"Deadline remplacée par: {args.deadline}")
    
    # Charger les variables d'environnement
    load_dotenv()
    
    jid_acheteur = os.getenv("BUYER_JID")
    pass_acheteur = os.getenv("BUYER_PASS")
    jid_vendeur = os.getenv("SELLER_JID")
    pass_vendeur = os.getenv("SELLER_PASS")
    
    if not all([jid_acheteur, pass_acheteur, jid_vendeur, pass_vendeur]):
        print("Erreur: Identifiants XMPP manquants dans l'environnement")
        print("Requis: BUYER_JID, BUYER_PASS, SELLER_JID, SELLER_PASS")
        print("Créez un fichier .env ou définissez les variables d'environnement")
        sys.exit(1)
    
    # Exécuter la négociation
    try:
        resultats = asyncio.run(executer_negociation(
            jid_acheteur=jid_acheteur,
            pass_acheteur=pass_acheteur,
            jid_vendeur=jid_vendeur,
            pass_vendeur=pass_vendeur,
            strategie_acheteur=strategie_acheteur,
            strategie_vendeur=strategie_vendeur,
            domaine=scenario,
            timeout=args.timeout
        ))
        
        afficher_resultats(resultats)
        
    except KeyboardInterrupt:
        print("\nNégociation interrompue par l'utilisateur")
        sys.exit(0)
    except Exception as e:
        print(f"\nErreur durant la négociation: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()