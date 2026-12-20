"""
GIKFix Comprehensive Test Suite Runner
Executes AI, Backend API, Vision Pipeline, CS325 Features, and Security/RBAC tests
against isolated temporary SQLite databases (live `backend/gikfix.db` is never wiped).
"""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from tests.test_ai import TestAIServices
from tests.test_api import TestBackendAPI
from tests.test_cs325_features import TestCS325Features
from tests.test_locations_and_sections import TestLocationsAndSections
from tests.test_security_rbac import TestSecurityAndRBAC
from tests.test_vision import TestVisionPipeline


def run_tests():
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(TestAIServices))
    suite.addTests(loader.loadTestsFromTestCase(TestBackendAPI))
    suite.addTests(loader.loadTestsFromTestCase(TestVisionPipeline))
    suite.addTests(loader.loadTestsFromTestCase(TestCS325Features))
    suite.addTests(loader.loadTestsFromTestCase(TestSecurityAndRBAC))
    suite.addTests(loader.loadTestsFromTestCase(TestLocationsAndSections))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print("\n" + "=" * 55)
    print(" GIKFix Automated Test Suite Summary")
    print(f" Tests Run: {result.testsRun}")
    print(f" Failures:  {len(result.failures)}")
    print(f" Errors:    {len(result.errors)}")
    print(f" System Health: {'PASS - ALL SYSTEMS OPERATIONAL' if result.wasSuccessful() else 'FAIL'}")
    print("=" * 55)

    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(run_tests())
