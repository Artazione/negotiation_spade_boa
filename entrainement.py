"""
Script d'entraînement pour l'agent Adaptive.
Lance plusieurs négociations successives pour observer l'apprentissage.
"""

import argparse
import asyncio
import json
import os
import sys
from typing import List, Dict, Any
from dotenv import load_dotenv

from agents import AgentNegociation, ROLE_ACHETEUR, ROLE_VENDEUR


async def executer_episode(
    episode_num: int,
    jid_acheteur: str,
    pass_acheteur: str,
    jid_vendeur: str,
    pass_vendeur: str,
    strategie_acheteur: str,
    strategie_vendeur: str,
    domaine: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Exécute un épisode de négociation.
    
    Args:
        episode_num: Numéro de l'épisode
        jid_acheteur: JID de l'acheteur
        pass_acheteur: Mot de passe de l'acheteur
        jid_vendeur: JID du vendeur
        pass_vendeur: Mot de passe du vendeur
        strategie_acheteur: Stratégie de l'acheteur
        strategie_vendeur: Stratégie du vendeur
        domaine: Paramètres du domaine
    
    Returns:
        Résultats de l'épisode
    """
    print(f"\n{'='*70}")
    print(f"ÉPISODE {episode_num}")
    print(f"{'='*70}")
    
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
    
    # Attendre la fin de la négociation
    timeout = 60
    temps_debut = asyncio.get_event_loop().time()
    
    while True:
        await asyncio.sleep(0.5)
        
        acheteur_termine = acheteur.comportement and acheteur.comportement.negociation_terminee
        vendeur_termine = vendeur.comportement and vendeur.comportement.negociation_terminee
        
        if acheteur_termine and vendeur_termine:
            break
        
        temps_ecoule = asyncio.get_event_loop().time() - temps_debut
        if temps_ecoule > timeout:
            print(f"⏱️  Timeout après {timeout}s")
            break
    
    # Attendre un peu pour les messages finaux
    await asyncio.sleep(1)
    
    # Obtenir les résultats
    resultat_acheteur = acheteur.obtenir_resultat()
    resultat_vendeur = vendeur.obtenir_resultat()
    
    # Arrêter les agents
    await acheteur.stop()
    await vendeur.stop()
    
    return {
        "episode": episode_num,
        "acheteur": resultat_acheteur,
        "vendeur": resultat_vendeur
    }


def afficher_resume_episode(resultats: Dict[str, Any]):
    """
    Affiche un résumé de l'épisode.
    
    Args:
        resultats: Résultats de l'épisode
    """
    acheteur = resultats["acheteur"]
    vendeur = resultats["vendeur"]
    episode = resultats["episode"]
    
    accord = acheteur["accord"] and vendeur["accord"]
    
    if accord:
        print(f"✓ Accord à ${acheteur['prix_final']:.2f} en {acheteur['tours']} tours")
        print(f"  Utilités: Acheteur={acheteur['utilite']:.3f}, Vendeur={vendeur['utilite']:.3f}")
    else:
        print(f"✗ Échec après {max(acheteur.get('tours', 0), vendeur.get('tours', 0))} tours")
    
    # Afficher les Q-values si adaptive
    if acheteur["strategie"] == "adaptive" and "q_values" in acheteur:
        print(f"  Q-values acheteur: {acheteur['q_values']}")
        print(f"  Stratégies utilisées: {acheteur.get('historique_strategies', [])}")
    
    if vendeur["strategie"] == "adaptive" and "q_values" in vendeur:
        print(f"  Q-values vendeur: {vendeur['q_values']}")
        print(f"  Stratégies utilisées: {vendeur.get('historique_strategies', [])}")


async def entrainer_agent(
    n_episodes: int,
    jid_acheteur: str,
    pass_acheteur: str,
    jid_vendeur: str,
    pass_vendeur: str,
    strategie_acheteur: str,
    strategie_vendeur: str,
    domaine: Dict[str, Any]
):
    """
    Entraîne l'agent sur plusieurs épisodes.
    
    Args:
        n_episodes: Nombre d'épisodes d'entraînement
        jid_acheteur: JID de l'acheteur
        pass_acheteur: Mot de passe de l'acheteur
        jid_vendeur: JID du vendeur
        pass_vendeur: Mot de passe du vendeur
        strategie_acheteur: Stratégie de l'acheteur
        strategie_vendeur: Stratégie du vendeur
        domaine: Paramètres du domaine
    """
    print(f"\n🎓 DÉBUT DE L'ENTRAÎNEMENT")
    print(f"Nombre d'épisodes: {n_episodes}")
    print(f"Stratégies: {strategie_acheteur} vs {strategie_vendeur}")
    
    historique_entrainement = []
    
    for episode in range(1, n_episodes + 1):
        try:
            resultats = await executer_episode(
                episode_num=episode,
                jid_acheteur=jid_acheteur,
                pass_acheteur=pass_acheteur,
                jid_vendeur=jid_vendeur,
                pass_vendeur=pass_vendeur,
                strategie_acheteur=strategie_acheteur,
                strategie_vendeur=strategie_vendeur,
                domaine=domaine
            )
            
            afficher_resume_episode(resultats)
            historique_entrainement.append(resultats)
            
        except KeyboardInterrupt:
            print("\n⚠️  Entraînement interrompu par l'utilisateur")
            break
        except Exception as e:
            print(f"❌ Erreur à l'épisode {episode}: {e}")
            continue
    
    # Afficher le résumé final
    afficher_resume_final(historique_entrainement, strategie_acheteur, strategie_vendeur)


def afficher_resume_final(historique: List[Dict[str, Any]], strat_acheteur: str, strat_vendeur: str):
    """
    Affiche un résumé final de l'entraînement.
    
    Args:
        historique: Liste des résultats de tous les épisodes
        strat_acheteur: Stratégie de l'acheteur
        strat_vendeur: Stratégie du vendeur
    """
    if not historique:
        return
    
    print(f"\n{'='*70}")
    print(f"📊 RÉSUMÉ DE L'ENTRAÎNEMENT ({len(historique)} épisodes)")
    print(f"{'='*70}")
    
    # Statistiques globales
    accords = sum(1 for h in historique if h["acheteur"]["accord"])
    taux_accord = accords / len(historique) * 100
    
    print(f"\nTaux d'accord: {accords}/{len(historique)} ({taux_accord:.1f}%)")
    
    if accords > 0:
        utilites_acheteur = [h["acheteur"]["utilite"] for h in historique if h["acheteur"]["accord"]]
        utilites_vendeur = [h["vendeur"]["utilite"] for h in historique if h["vendeur"]["accord"]]
        
        print(f"Utilité moyenne acheteur: {sum(utilites_acheteur)/len(utilites_acheteur):.3f}")
        print(f"Utilité moyenne vendeur: {sum(utilites_vendeur)/len(utilites_vendeur):.3f}")
    
    # Évolution des Q-values pour l'agent adaptive
    if strat_acheteur == "adaptive":
        print(f"\n📈 Évolution des Q-values de l'acheteur:")
        for i, h in enumerate(historique[-5:], start=max(1, len(historique)-4)):
            if "q_values" in h["acheteur"]:
                print(f"  Épisode {i}: {h['acheteur']['q_values']}")
    
    if strat_vendeur == "adaptive":
        print(f"\n📈 Évolution des Q-values du vendeur:")
        for i, h in enumerate(historique[-5:], start=max(1, len(historique)-4)):
            if "q_values" in h["vendeur"]:
                print(f"  Épisode {i}: {h['vendeur']['q_values']}")
    
    print(f"\n{'='*70}\n")


def main():
    """Point d'entrée principal."""
    parser = argparse.ArgumentParser(description="Entraîner l'agent Adaptive sur plusieurs épisodes")
    parser.add_argument("--episodes", type=int, default=10,
                       help="Nombre d'épisodes d'entraînement (défaut: 10)")
    parser.add_argument("--vendeur", type=str, default="random",
                       help="Stratégie du vendeur (défaut: random)")
    parser.add_argument("--acheteur", type=str, default="adaptive",
                       help="Stratégie de l'acheteur (défaut: adaptive)")
    parser.add_argument("--v_b", type=float, default=100.0,
                       help="Valorisation acheteur (défaut: 100)")
    parser.add_argument("--c_s", type=float, default=40.0,
                       help="Coût vendeur (défaut: 40)")
    parser.add_argument("--deadline", type=int, default=30,
                       help="Deadline en tours (défaut: 30)")
    
    args = parser.parse_args()
    
    # Charger les variables d'environnement
    load_dotenv()
    
    jid_acheteur = os.getenv("BUYER_JID")
    pass_acheteur = os.getenv("BUYER_PASS")
    jid_vendeur = os.getenv("SELLER_JID")
    pass_vendeur = os.getenv("SELLER_PASS")
    
    if not all([jid_acheteur, pass_acheteur, jid_vendeur, pass_vendeur]):
        print("❌ Erreur: Identifiants XMPP manquants")
        print("Créez un fichier .env avec BUYER_JID, BUYER_PASS, SELLER_JID, SELLER_PASS")
        sys.exit(1)
    
    # Définir le domaine
    domaine = {
        "v_b": args.v_b,
        "c_s": args.c_s,
        "p_min": 30.0,
        "p_max": 120.0,
        "deadline": args.deadline
    }
    
    # Lancer l'entraînement
    try:
        asyncio.run(entrainer_agent(
            n_episodes=args.episodes,
            jid_acheteur=jid_acheteur,
            pass_acheteur=pass_acheteur,
            jid_vendeur=jid_vendeur,
            pass_vendeur=pass_vendeur,
            strategie_acheteur=args.acheteur,
            strategie_vendeur=args.vendeur,
            domaine=domaine
        ))
    except KeyboardInterrupt:
        print("\n👋 Entraînement arrêté")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Erreur: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
