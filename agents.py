"""
Agents SPADE pour la négociation bilatérale.
Implémente Acheteur et Vendeur avec 4 stratégies : Random, Careful, Imitating, Adaptive.
"""

import asyncio
import json
import os
import random
from typing import Optional, List, Dict, Any
from spade.agent import Agent
from spade.behaviour import CyclicBehaviour
from spade.message import Message
import numpy as np

from domain import (
    calculer_utilite_acheteur, calculer_utilite_vendeur,
    borner_prix, est_acceptable
)
from protocol import (
    MessageNegociation, PERFORMATIVE_OFFRE, PERFORMATIVE_ACCEPTER,
    PERFORMATIVE_REJETER, PERFORMATIVE_CONTRE_OFFRE, PERFORMATIVE_FIN,
    ROLE_ACHETEUR, ROLE_VENDEUR, creer_message_offre, creer_message_contre_offre,
    creer_message_accepter, creer_message_rejeter, creer_message_fin
)


class ComportementNegociation(CyclicBehaviour):
    """Comportement de base pour la négociation."""
    
    def __init__(self, role: str, strategie: str, domaine: Dict[str, Any], jid_adversaire: str):
        """
        Initialise le comportement de négociation.
        
        Args:
            role: 'acheteur' ou 'vendeur'
            strategie: Nom de la stratégie
            domaine: Dictionnaire des paramètres du domaine
            jid_adversaire: JID de l'adversaire
        """
        super().__init__()
        self.role = role
        self.strategie = strategie
        self.v_b = domaine["v_b"]
        self.c_s = domaine["c_s"]
        self.p_min = domaine["p_min"]
        self.p_max = domaine["p_max"]
        self.deadline = domaine["deadline"]
        self.jid_adversaire = jid_adversaire
        
        # État de la négociation
        self.num_tour = 0
        self.dernier_prix = None
        self.dernier_prix_adversaire = None
        self.historique: List[float] = []
        self.historique_adversaire: List[float] = []
        self.negociation_terminee = False
        self.prix_final = None
        self.accord_atteint = False
        
        # État spécifique aux stratégies
        self.pente_ema = 0.0
        self.alpha_ema = 0.3
        
        # État de la stratégie Adaptive (AMÉLIORÉ)
        self.sous_strategies = ["random", "careful", "imitating"]
        self.fichier_q_values = f"q_values_{role}_adaptive.json"
        self.valeurs_q = self.charger_q_values()
        self.epsilon = 0.2  # Augmenté à 20% pour plus d'exploration
        self.historique_strategies: List[str] = []  # Garder trace de TOUTES les stratégies utilisées
        self.sous_strategie_actuelle = None
    
    def charger_q_values(self) -> Dict[str, float]:
        """
        Charge les Q-values depuis un fichier JSON ou initialise à zéro.
        
        Returns:
            Dictionnaire des Q-values
        """
        if self.strategie != "adaptive":
            return {}
        
        chemin_complet = os.path.abspath(self.fichier_q_values)
        print(f"[{self.role}] 📁 Tentative de chargement: {chemin_complet}")
        
        if os.path.exists(self.fichier_q_values):
            try:
                with open(self.fichier_q_values, 'r') as f:
                    valeurs = json.load(f)
                    print(f"[{self.role}] ✅ Q-values chargées: {valeurs}")
                    return valeurs
            except Exception as e:
                print(f"[{self.role}] ⚠️  Erreur de chargement: {e}, initialisation à zéro")
        else:
            print(f"[{self.role}] ℹ️  Fichier inexistant, création à venir")
        
        print(f"[{self.role}] 🆕 Nouvelles Q-values initialisées à zéro")
        return {s: 0.0 for s in self.sous_strategies}
    
    def sauvegarder_q_values(self):
        """Sauvegarde les Q-values dans un fichier JSON."""
        if self.strategie != "adaptive":
            return
        
        try:
            chemin_complet = os.path.abspath(self.fichier_q_values)
            with open(self.fichier_q_values, 'w') as f:
                json.dump(self.valeurs_q, f, indent=2)
            print(f"[{self.role}] 💾 Q-values sauvegardées dans {chemin_complet}")
            print(f"[{self.role}] 💾 Contenu: {self.valeurs_q}")
        except Exception as e:
            print(f"[{self.role}] ⚠️  Erreur de sauvegarde: {e}")
    
    async def run(self):
        """Boucle principale du comportement."""
        if self.negociation_terminee:
            await asyncio.sleep(0.1)
            return
        
        msg = await self.receive(timeout=10)
        
        if msg is None:
            # Le vendeur commence la négociation
            if self.role == ROLE_VENDEUR and self.num_tour == 0:
                await self.envoyer_offre_initiale()
            return
        
        try:
            msg_nego = MessageNegociation.depuis_json(msg.body)
            await self.traiter_message(msg_nego)
        except Exception as e:
            print(f"[{self.role}] Erreur lors du traitement du message : {e}")
    
    async def envoyer_offre_initiale(self):
        """Le vendeur envoie la première offre."""
        self.num_tour = 1
        prix = self.generer_offre()
        self.dernier_prix = prix
        self.historique.append(prix)
        
        msg_nego = creer_message_offre(self.role, prix, self.num_tour)
        await self.envoyer_message(msg_nego)
        print(f"[{self.role}] Tour {self.num_tour}: Offre initiale ${prix:.2f}")
    
    async def traiter_message(self, msg_nego: MessageNegociation):
        """
        Traite un message de négociation reçu.
        
        Args:
            msg_nego: Message reçu
        """
        perf = msg_nego.performative
        
        if perf == PERFORMATIVE_FIN:
            self.negociation_terminee = True
            print(f"[{self.role}] Négociation terminée par l'adversaire")
            self.mettre_a_jour_strategie_adaptive(succes=False)
            return
        
        if perf == PERFORMATIVE_ACCEPTER:
            self.negociation_terminee = True
            self.accord_atteint = True
            self.prix_final = msg_nego.prix
            print(f"[{self.role}] Accord atteint à ${self.prix_final:.2f}")
            self.mettre_a_jour_strategie_adaptive(succes=True)
            return
        
        if perf == PERFORMATIVE_REJETER:
            self.negociation_terminee = True
            print(f"[{self.role}] Offre rejetée par l'adversaire")
            self.mettre_a_jour_strategie_adaptive(succes=False)
            return
        
        # Traiter offre ou contre-offre
        if perf in [PERFORMATIVE_OFFRE, PERFORMATIVE_CONTRE_OFFRE]:
            prix_adversaire = msg_nego.prix
            self.dernier_prix_adversaire = prix_adversaire
            self.historique_adversaire.append(prix_adversaire)
            
            print(f"[{self.role}] Tour {msg_nego.num_tour}: Offre reçue ${prix_adversaire:.2f}")
            
            # Vérifier si acceptable ET intéressant
            doit_accepter = False
            
            if est_acceptable(prix_adversaire, self.role, self.v_b, self.c_s):
                # Calculer l'utilité si on accepte maintenant
                if self.role == ROLE_ACHETEUR:
                    utilite = calculer_utilite_acheteur(prix_adversaire, self.v_b, self.c_s)
                    # SEUIL ACHETEUR : Accepter si utilité > 0.7 OU deadline proche
                    seuil_acceptation_acheteur = 0.7  # Modifier ici pour changer le seuil
                    doit_accepter = (utilite > seuil_acceptation_acheteur) or (self.num_tour > self.deadline * 0.8)
                else:  # VENDEUR
                    utilite = calculer_utilite_vendeur(prix_adversaire, self.v_b, self.c_s)
                    # SEUIL VENDEUR : Accepter si utilité > 0.3 OU deadline proche
                    seuil_acceptation_vendeur = 0.4  # Modifier ici pour changer le seuil
                    doit_accepter = (utilite > seuil_acceptation_vendeur) or (self.num_tour > self.deadline * 0.8)
            
            if doit_accepter:
                # Accepter l'offre
                self.num_tour = msg_nego.num_tour + 1
                msg_accepter = creer_message_accepter(self.role, prix_adversaire, self.num_tour)
                await self.envoyer_message(msg_accepter)
                
                self.negociation_terminee = True
                self.accord_atteint = True
                self.prix_final = prix_adversaire
                print(f"[{self.role}] Acceptation de l'offre à ${prix_adversaire:.2f} (utilité: {utilite:.3f})")
                self.mettre_a_jour_strategie_adaptive(succes=True)
                return
            
            # Vérifier la deadline
            self.num_tour = msg_nego.num_tour + 1
            if self.num_tour > self.deadline:
                msg_fin = creer_message_fin(self.role, self.num_tour, "deadline")
                await self.envoyer_message(msg_fin)
                self.negociation_terminee = True
                print(f"[{self.role}] Deadline atteinte, pas d'accord")
                self.mettre_a_jour_strategie_adaptive(succes=False)
                return
            
            # Générer une contre-offre
            prix_contre = self.generer_offre()
            self.dernier_prix = prix_contre
            self.historique.append(prix_contre)
            
            msg_contre = creer_message_contre_offre(self.role, prix_contre, self.num_tour)
            await self.envoyer_message(msg_contre)
            print(f"[{self.role}] Tour {self.num_tour}: Contre-offre ${prix_contre:.2f}")
    
    async def envoyer_message(self, msg_nego: MessageNegociation):
        """
        Envoie un message SPADE.
        
        Args:
            msg_nego: Message de négociation à envoyer
        """
        msg_spade = Message(to=self.jid_adversaire)
        msg_spade.body = msg_nego.vers_json()
        msg_spade.metadata = msg_nego.obtenir_metadonnees_spade()
        await self.send(msg_spade)
    
    def generer_offre(self) -> float:
        """
        Génère une offre basée sur la stratégie.
        
        Returns:
            Prix proposé
        """
        if self.strategie == "random":
            prix = self.strategie_random()
        elif self.strategie == "careful":
            prix = self.strategie_careful()
        elif self.strategie == "imitating":
            prix = self.strategie_imitating()
        elif self.strategie == "adaptive":
            prix = self.strategie_adaptive()
        else:
            prix = self.strategie_random()
        
        # Appliquer les contraintes du domaine
        prix = borner_prix(prix, self.p_min, self.p_max)
        
        # Contraintes spécifiques au rôle
        if self.role == ROLE_VENDEUR:
            # Le vendeur ne doit jamais descendre sous son coût
            prix = max(prix, self.c_s)
            # Monotonicité : les prix ne peuvent que descendre (pas augmenter)
            if self.dernier_prix is not None:
                prix = min(prix, self.dernier_prix)
                # Mais toujours respecter le plancher du coût
                prix = max(prix, self.c_s)
        else:  # ACHETEUR
            # L'acheteur ne doit jamais dépasser sa valorisation
            prix = min(prix, self.v_b)
        
        return prix
    
    def strategie_random(self) -> float:
        """Stratégie de marche aléatoire avec bornes et convergence."""
        progres = self.num_tour / self.deadline if self.deadline > 0 else 0
        
        if self.role == ROLE_VENDEUR:
            # Commence haut, réduit progressivement la borne supérieure
            if self.dernier_prix is None:
                return random.uniform(self.v_b * 0.85, self.p_max)
            else:
                # Stratégie : descente aléatoire mais garantie
                # Calculer le prix cible (entre coût et dernier prix)
                cible = self.c_s * (1.001 + (1 - progres) * 0.02)  # De 1.021 à 1.001
                
                # Descente aléatoire entre cible et prix actuel
                if random.random() < 0.7:  # 70% du temps : descendre
                    borne_inf = max(cible, self.c_s)
                    borne_sup = self.dernier_prix * 0.99  # Descendre d'au moins 1%
                    
                    if borne_inf >= borne_sup:
                        # Forcer descente minimale
                        return max(self.dernier_prix * 0.98, self.c_s * 1.001)
                    
                    return random.uniform(borne_inf, borne_sup)
                else:  # 30% du temps : rester stable
                    return max(self.dernier_prix, self.c_s)
                
        else:  # ACHETEUR
            # Détermine la borne supérieure : ne JAMAIS dépasser l'offre du vendeur
            if self.dernier_prix_adversaire is not None:
                plafond_max = self.dernier_prix_adversaire * 0.98  # 2% en dessous
            else:
                plafond_max = self.v_b * 0.95
            
            # Première offre de l'acheteur
            if self.dernier_prix is None:
                borne_inf = self.p_min
                borne_sup = min(self.c_s * 1.15, plafond_max, self.v_b * 0.95)
                return random.uniform(borne_inf, borne_sup)
            else:
                # Offres suivantes : marche aléatoire avec tendance à la hausse
                if random.random() < 0.7:  # 70% du temps : monter
                    borne_inf = self.dernier_prix * 1.01  # Monter d'au moins 1%
                    borne_sup = min(
                        plafond_max,
                        self.dernier_prix + (self.v_b - self.dernier_prix) * 0.2,
                        self.v_b * 0.95
                    )
                    
                    if borne_inf >= borne_sup:
                        return min(borne_inf, borne_sup, self.v_b)
                    
                    return random.uniform(borne_inf, borne_sup)
                else:  # 30% du temps : rester stable
                    return self.dernier_prix
    
    def strategie_careful(self) -> float:
        """Petites concessions linéaires prudentes."""
        progres = self.num_tour / self.deadline if self.deadline > 0 else 0
        
        if self.role == ROLE_VENDEUR:
            # Commence au max, concède vers le prix de réservation
            # Concession basée sur le temps pour assurer la convergence
            cible = self.c_s + (self.p_max - self.c_s) * 0.1  # Garde 10% de marge au-dessus du coût
            prix_ideal = self.p_max - (self.p_max - cible) * (progres ** 0.5)
            
            # Force une descente monotone en allant toujours en dessous du dernier prix
            if self.dernier_prix is not None:
                # S'assurer qu'on descend à chaque fois
                pas = (self.dernier_prix - cible) * 0.08  # 8% de pas vers la cible
                prix_ideal = min(prix_ideal, self.dernier_prix - pas)
            
            return prix_ideal
        else:  # ACHETEUR
            # Commence au min, concède vers le prix de réservation MAIS reste sous le vendeur
            cible = self.v_b - (self.v_b - self.p_min) * 0.1  # Garde 10% de marge sous la valorisation
            prix_ideal = self.p_min + (cible - self.p_min) * (progres ** 0.5)
            
            # Force une montée monotone
            if self.dernier_prix is not None:
                pas = (cible - self.dernier_prix) * 0.08  # 8% de pas vers la cible
                prix_ideal = max(prix_ideal, self.dernier_prix + pas)
            
            # CRITIQUE : L'acheteur ne doit JAMAIS dépasser l'offre actuelle du vendeur
            if self.dernier_prix_adversaire is not None:
                prix_ideal = min(prix_ideal, self.dernier_prix_adversaire * 0.99)
            else:
                # Même sans offre adverse, rester raisonnable
                prix_ideal = min(prix_ideal, self.v_b * 0.95)
            
            return prix_ideal
    
    def strategie_imitating(self) -> float:
        """Imite la pente de l'adversaire en utilisant une moyenne mobile exponentielle."""
        if len(self.historique_adversaire) < 2:
            # Pas assez d'historique, utilise la stratégie careful
            return self.strategie_careful()
        
        # Calcule le dernier mouvement de l'adversaire
        delta_adversaire = self.historique_adversaire[-1] - self.historique_adversaire[-2]
        
        # Met à jour la moyenne mobile exponentielle du comportement adverse
        self.pente_ema = self.alpha_ema * delta_adversaire + (1 - self.alpha_ema) * self.pente_ema
        
        # Facteur d'urgence basé sur la pression temporelle
        progres = self.num_tour / self.deadline if self.deadline > 0 else 0
        facteur_urgence = 1 + progres * 2  # Augmente les concessions avec le temps
        
        if self.role == ROLE_VENDEUR:
            # Imite le mouvement de l'acheteur mais reste au-dessus du coût
            if self.dernier_prix is None:
                return self.p_max
            # Concède davantage à l'approche de la deadline
            concession_base = (self.dernier_prix - self.c_s) * 0.03 * facteur_urgence
            # Ajoute une composante adaptative basée sur l'adversaire
            adaptatif = abs(self.pente_ema) * 0.3 if self.pente_ema > 0 else 0
            nouveau_prix = self.dernier_prix - concession_base - adaptatif
            return max(nouveau_prix, self.c_s * 1.05)  # Garde une petite marge
        else:  # ACHETEUR
            # Imite le mouvement du vendeur mais reste sous la valorisation ET sous l'offre du vendeur
            if self.dernier_prix is None:
                # Première offre : utiliser careful qui gère déjà la contrainte
                return self.strategie_careful()
            
            # Concède davantage à l'approche de la deadline
            concession_base = (self.v_b - self.dernier_prix) * 0.03 * facteur_urgence
            # Ajoute une composante adaptative basée sur l'adversaire
            adaptatif = abs(self.pente_ema) * 0.3 if self.pente_ema < 0 else 0
            nouveau_prix = self.dernier_prix + concession_base + adaptatif
            
            # CRITIQUE : L'acheteur ne doit JAMAIS dépasser l'offre actuelle du vendeur
            if self.dernier_prix_adversaire is not None:
                nouveau_prix = min(nouveau_prix, self.dernier_prix_adversaire * 0.99)
            
            return min(nouveau_prix, self.v_b * 0.95)  # Garde une petite marge
    
    def strategie_adaptive(self) -> float:
        """Stratégie epsilon-greedy sur les sous-stratégies."""
        # Sélectionne une sous-stratégie
        if random.random() < self.epsilon:
            # Exploration
            self.sous_strategie_actuelle = random.choice(self.sous_strategies)
        else:
            # Exploitation
            self.sous_strategie_actuelle = max(self.sous_strategies, key=lambda s: self.valeurs_q[s])
        
        # Exécute la sous-stratégie sélectionnée
        if self.sous_strategie_actuelle == "random":
            return self.strategie_random()
        elif self.sous_strategie_actuelle == "careful":
            return self.strategie_careful()
        elif self.sous_strategie_actuelle == "imitating":
            return self.strategie_imitating()
        else:
            return self.strategie_random()
    
    def mettre_a_jour_strategie_adaptive(self, succes: bool):
        """
        Met à jour les valeurs Q pour la stratégie adaptive.
        
        Args:
            succes: Si la négociation a réussi
        """
        if self.strategie != "adaptive" or self.sous_strategie_actuelle is None:
            return
        
        # Calcule la récompense
        if succes and self.prix_final is not None:
            if self.role == ROLE_ACHETEUR:
                recompense = calculer_utilite_acheteur(self.prix_final, self.v_b, self.c_s)
            else:
                recompense = calculer_utilite_vendeur(self.prix_final, self.v_b, self.c_s)
        else:
            recompense = 0.0
        
        # Mise à jour Q simple (moyenne mobile)
        alpha = 0.1
        self.valeurs_q[self.sous_strategie_actuelle] += alpha * (recompense - self.valeurs_q[self.sous_strategie_actuelle])
        
        print(f"[{self.role}] Valeurs Q mises à jour : {self.valeurs_q}")


class AgentNegociation(Agent):
    """Agent de négociation de base."""
    
    def __init__(self, jid: str, password: str, role: str, strategie: str, 
                 domaine: Dict[str, Any], jid_adversaire: str):
        """
        Initialise l'agent de négociation.
        
        Args:
            jid: JID de l'agent
            password: Mot de passe de l'agent
            role: 'acheteur' ou 'vendeur'
            strategie: Nom de la stratégie
            domaine: Paramètres du domaine
            jid_adversaire: JID de l'adversaire
        """
        super().__init__(jid, password)
        self.role = role
        self.strategie = strategie
        self.domaine = domaine
        self.jid_adversaire = jid_adversaire
        self.comportement: Optional[ComportementNegociation] = None
    
    async def setup(self):
        """Configure les comportements de l'agent."""
        print(f"[{self.role}] Agent démarré avec la stratégie '{self.strategie}'")
        self.comportement = ComportementNegociation(
            role=self.role,
            strategie=self.strategie,
            domaine=self.domaine,
            jid_adversaire=self.jid_adversaire
        )
        self.add_behaviour(self.comportement)
    
    def obtenir_resultat(self) -> Dict[str, Any]:
        """
        Obtient le résultat de la négociation.
        
        Returns:
            Dictionnaire de résultats
        """
        if self.comportement is None:
            return {"erreur": "Comportement non initialisé"}
        
        resultat = {
            "role": self.role,
            "strategie": self.strategie,
            "accord": self.comportement.accord_atteint,
            "prix_final": self.comportement.prix_final,
            "tours": self.comportement.num_tour,
            "historique": self.comportement.historique,
            "utilite": self.calculer_utilite() if self.comportement.accord_atteint else 0.0
        }
        
        # Ajouter les Q-values pour l'agent adaptive
        if self.strategie == "adaptive":
            resultat["q_values"] = self.comportement.valeurs_q
            resultat["historique_strategies"] = self.comportement.historique_strategies
        
        return resultat
    
    def calculer_utilite(self) -> float:
        """
        Calcule l'utilité de l'agent.
        
        Returns:
            Utilité normalisée
        """
        if self.comportement is None or self.comportement.prix_final is None:
            return 0.0
        
        if self.role == ROLE_ACHETEUR:
            return calculer_utilite_acheteur(
                self.comportement.prix_final,
                self.domaine["v_b"],
                self.domaine["c_s"]
            )
        else:
            return calculer_utilite_vendeur(
                self.comportement.prix_final,
                self.domaine["v_b"],
                self.domaine["c_s"]
            )