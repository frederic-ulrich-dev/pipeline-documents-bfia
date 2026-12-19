"""Rejoue les tests du serveur existant contre le serveur FastAPI (serveur.py).

Le contrat est identique, donc les tests aussi : on ne les réécrit pas. On recharge une
copie de chaque fichier de test dans laquelle « app » désigne serveur.py. Les
« patch("app.Modele") » des tests visent alors le serveur FastAPI. Le nom « app » est
rétabli après chaque classe, pour que les tests d'origine visent toujours app.py.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

import app as app_historique
import serveur


FICHIERS = ("test_serveur", "test_coffre", "test_consommation", "test_evaluation_serveur")


class AvecFastAPI:
    @classmethod
    def setUpClass(cls):
        sys.modules["app"] = serveur
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        try:
            super().tearDownClass()
        finally:
            sys.modules["app"] = app_historique


def charger_copie(nom):
    chemin = Path(__file__).with_name(nom + ".py")
    specification = importlib.util.spec_from_file_location(nom + "_fastapi", chemin)
    module = importlib.util.module_from_spec(specification)
    sys.modules["app"] = serveur
    try:
        specification.loader.exec_module(module)
    finally:
        sys.modules["app"] = app_historique
    return module


def load_tests(chargeur, tests, motif):
    suite = unittest.TestSuite()
    for nom in FICHIERS:
        module = charger_copie(nom)
        for attribut in dir(module):
            classe = getattr(module, attribut)
            if (isinstance(classe, type) and issubclass(classe, unittest.TestCase)
                    and classe.__module__ == module.__name__):
                copie = type(attribut + "FastAPI", (AvecFastAPI, classe), {"__module__": __name__})
                suite.addTests(chargeur.loadTestsFromTestCase(copie))
    return suite
