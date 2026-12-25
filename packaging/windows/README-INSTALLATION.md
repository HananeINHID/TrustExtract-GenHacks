# TrustExtract — Installation Windows

## Prérequis

Windows 10 ou 11 64 bits, processeur x64, 8 Go de RAM au minimum recommandés
(16 Go conseillés), espace libre suffisant pour l’installation. Le traitement
local utilise le processeur. Python et Node.js ne sont pas nécessaires.
Une connexion Internet est nécessaire pour l’extraction distante.

## Installation

1. Vérifiez le SHA-256 fourni avec l’installateur.
2. Lancez `TrustExtract-Setup.exe` et choisissez le dossier d’installation.
3. Ouvrez TrustExtract depuis le menu Démarrer ou le raccourci de bureau.
4. Le lanceur attend le chargement du modèle puis ouvre le navigateur.
   Gardez sa fenêtre ouverte pendant l’utilisation. Ctrl+C ferme les
   composants démarrés par ce lanceur.

## Utilisation

Importez un PDF avec du texte sélectionnable, vérifiez les segments détectés,
effectuez les corrections nécessaires et approuvez la révision avant de lancer
l’extraction. Les PDF constitués uniquement d’images ne sont pas pris en charge.
Le modèle local est fourni dans le dossier d’installation.

Le mode réel et l’extraction distante nécessitent une configuration de
production autorisée pour le compagnon et les services distants. Cette
distribution de développement n’inclut pas de secret de connexion local et
ne garantit pas la disponibilité de l’extraction distante.

## Dépannage

- Si le lanceur signale un port occupé, fermez l’autre instance de TrustExtract
  si vous l’avez ouverte. Les ports attendus sont 8000 et 5173.
- Si le modèle ne charge pas, vérifiez l’espace mémoire et réinstallez le
  paquet complet.
- Si l’extraction distante échoue, vérifiez la connexion Internet et contactez
  le responsable de la configuration de production.

## Désinstallation

Utilisez Applications installées dans les paramètres Windows. Les fichiers
personnels et les données utilisateur de `%LOCALAPPDATA%\TrustExtract` ne sont
pas supprimés par l’installateur.

Ce paquet n’est pas signé numériquement en l’absence de certificat de signature.
