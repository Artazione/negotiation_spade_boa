# Négociation SPADE - Vente de Livres

Système multi-agents de négociation bilatérale implémenté avec SPADE 4.1.x.

## Installation

```bash
pip install -r requirements.txt
```

## Configuration XMPP

### Créer les comptes agents

Vous devez disposer d'un serveur XMPP (Prosody, Openfire, Tigase) et créer deux comptes :
- Un pour le vendeur (ex: `seller@localhost`)
- Un pour l'acheteur (ex: `buyer@localhost`)

### Variables d'environnement

Créez un fichier `.env` à la racine :

```env
BUYER_JID=buyer@localhost
BUYER_PASS=buyer_password
SELLER_JID=seller@localhost
SELLER_PASS=seller_password
XMPP_HOST=localhost
XMPP_PORT=5222
```

## Concepts fondamentaux

### Paramètres du domaine de négociation

Chaque négociation est définie par 5 paramètres clés :

| Paramètre | Symbole | Description | Exemple |
|-----------|---------|-------------|---------|
| **Valorisation acheteur** | `v_b` | Prix maximum que l'acheteur est prêt à payer | 100€ |
| **Coût vendeur** | `c_s` | Prix minimum acceptable pour le vendeur (son coût) | 40€ |
| **Prix minimum** | `p_min` | Borne inférieure du domaine | 30€ |
| **Prix maximum** | `p_max` | Borne supérieure du domaine | 120€ |
| **Deadline** | `deadline` | Nombre maximum de tours de négociation | 30 tours |

### Zone d'Accord Possible (ZOPA)

La **ZOPA** (Zone Of Possible Agreement) est l'intervalle où un accord mutuellement bénéfique existe :

```
ZOPA = [max(c_s, p_min), min(v_b, p_max)]
```

**Exemple** :
- Si `v_b = 100€` et `c_s = 40€` → ZOPA = [40€, 100€] ✓ Accord possible
- Si `v_b = 50€` et `c_s = 80€` → ZOPA vide ✗ Accord impossible

### Calcul de l'utilité

L'**utilité** mesure la satisfaction d'un agent, normalisée entre 0 et 1 :

**Acheteur** (préfère les prix bas) :
```python
utilite_acheteur = (v_b - prix) / (v_b - c_s)
```

**Vendeur** (préfère les prix hauts) :
```python
utilite_vendeur = (prix - c_s) / (v_b - c_s)
```

**Exemple concret** avec `v_b=100€`, `c_s=40€`, accord à **70€** :
- Utilité acheteur = (100-70)/(100-40) = **0.50** (50% de satisfaction)
- Utilité vendeur = (70-40)/(100-40) = **0.50** (50% de satisfaction)
- Utilité jointe = 0.50 + 0.50 = **1.0** (optimum de Pareto)

### Seuils d'acceptation

Les agents n'acceptent pas n'importe quelle offre, même si elle est dans la ZOPA. Ils ont des **seuils d'utilité minimum** :

| Agent | Seuil par défaut | Signification |
|-------|------------------|---------------|
| **Acheteur** | 0.7 | Accepte si obtient ≥70% de la valeur possible |
| **Vendeur** | 0.4 | Accepte si obtient ≥40% de la valeur possible |

**Note** : Ces seuils peuvent être modifiés dans `agents.py`, fonction `traiter_message()` :
```python
seuil_acceptation_acheteur = 0.7  # Modifier ici
seuil_acceptation_vendeur = 0.4   # Modifier ici
```

**Impact des seuils** :
- **Seuils élevés** (ex: 0.9) → Agents exigeants → Négociations longues ou échecs
- **Seuils bas** (ex: 0.3) → Agents coopératifs → Accords rapides
- **Asymétrie** (0.7 vs 0.3) → Simule un rapport de force entre les parties

## Utilisation

### Lancer un duel simple

```bash
python negotiation.py --vendeur careful --acheteur careful --scenario scenarios.json:sc1 --deadline 30 --seed 42
```

### Paramètres disponibles

- `--vendeur` : stratégie vendeur (`random`, `careful`, `imitating`, `adaptive`)
- `--acheteur` : stratégie acheteur (idem)
- `--scenario` : fichier JSON et ID du scénario (format `fichier:id`)
- `--deadline` : nombre maximum de tours (défaut: 30)
- `--seed` : graine aléatoire pour reproductibilité

## Stratégies

1. **Random** : Offres aléatoires avec convergence progressive
   - Explore l'espace de recherche avec du hasard
   - Converge progressivement vers la ZOPA avec le temps
   
2. **Careful** : Petites concessions linéaires prudentes
   - Fait des concessions régulières et prévisibles
   - Concessions de ~8% par tour vers le prix de réservation
   
3. **Imitating** : Imite la pente adverse (EMA α=0.3)
   - Observe le comportement de l'adversaire
   - Adapte ses concessions en fonction (moyenne mobile exponentielle)
   
4. **Adaptive** : ε-greedy sur les 3 stratégies précédentes (apprentissage)
   - Combine les 3 stratégies ci-dessus
   - Apprentissage par renforcement (Q-learning)
   - Explore (ε=10%) puis exploite la meilleure stratégie

## Exemples d'exécution

### Exemple 1 : Scénario facile
```bash
python negotiation.py --vendeur careful --acheteur imitating --scenario scenarios.json:sc1 --seed 42
```
**Résultat attendu** : Accord en 5-15 tours, utilités équilibrées

### Exemple 2 : Scénario difficile (ZOPA étroite)
```bash
python negotiation.py --vendeur careful --acheteur careful --scenario scenarios.json:sc2 --seed 100
```
**Résultat attendu** : Accord en 15-25 tours, négociation serrée

### Exemple 3 : Scénario impossible
```bash
python negotiation.py --vendeur adaptive --acheteur adaptive --scenario scenarios.json:sc3 --seed 42
```
**Résultat attendu** : Échec après 30 tours (pas de ZOPA)

### Exemple 4 : Apprentissage adaptatif
```bash
python negotiation.py --vendeur adaptive --acheteur random --scenario scenarios.json:sc1 --seed 200
```
**Observation** : Les Q-values de l'agent adaptive évoluent pendant la négociation

## Architecture

```
nego-spade/
├─ requirements.txt    # Dépendances
├─ README.md          # Ce fichier
├─ domaine.py         # Utilitaires domaine (prix, utilités)
├─ protocole.py       # Schémas messages SPADE
├─ agents.py          # Classes agents + 4 stratégies
├─ negotiation.py        # Script principal CLI
└─ scenarios.json     # Scénarios de test
```

## Analyse des résultats

### Métriques clés

Après chaque négociation, le système affiche :

- **Prix final** : Prix de l'accord (ou échec si pas d'accord)
- **Nombre de tours** : Durée de la négociation
- **Utilité acheteur** : Satisfaction de l'acheteur [0-1]
- **Utilité vendeur** : Satisfaction du vendeur [0-1]
- **Utilité jointe** : Somme des utilités (max = 1.0 = optimum de Pareto)
- **Historique des prix** : Évolution des offres au fil des tours