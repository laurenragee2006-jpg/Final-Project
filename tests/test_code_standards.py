"""
test_code_standards.py — Automated checks of the AGENTS.md coding standards (Phase 9).

Run from the project folder:
    python3 -m unittest discover -s tests -t . -v

These tests READ the project's .py files (they never run or change them) and check:
  * every third-party import is approved (customtkinter, Pillow) - everything else is
    the standard library or our own packages
  * no SQL text is built with f-strings, "+", "%", or .format()
  * every database call in logic/ sits inside a try/except block
  * GUI and logic modules never talk to sqlite3 directly (SQL stays in database/)
  * variables, parameters, and attributes use the approved Hungarian prefixes
"""

import ast
import os
import re
import sys
import unittest

strProjectRoot = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Approved Hungarian prefixes (AGENTS.md section 3).
tplApprovedPrefixes = ("str", "int", "flt", "bln", "lst", "tpl", "dct", "obj",
                       "frm", "lbl", "btn", "ent", "cmb", "txt", "tbl", "swt", "tab", "img")
objHungarianPattern = re.compile(r"^({})[A-Z0-9]".format("|".join(tplApprovedPrefixes)))
objSqlPattern = re.compile(r"\b(SELECT|INSERT INTO|UPDATE \w+ SET|DELETE FROM)\b")

tplApprovedThirdParty = ("customtkinter", "PIL")
tplOwnPackages = ("config", "database", "logic", "gui", "validation", "scripts", "tests", "main")


def listProjectFiles():
    lstFiles = []
    for strFolder, lstSubfolders, lstNames in os.walk(strProjectRoot):
        lstSubfolders[:] = [strSub for strSub in lstSubfolders if strSub not in (".venv", "__pycache__", ".git")]
        for strName in lstNames:
            if strName.endswith(".py"):
                lstFiles.append(os.path.join(strFolder, strName))
    return sorted(lstFiles)


def parseFile(strPath):
    with open(strPath, encoding="utf-8") as objFile:
        return ast.parse(objFile.read())


class TestCodeStandards(unittest.TestCase):

    def testOnlyApprovedLibrariesAreImported(self):
        tplStandardLibrary = tuple(sys.stdlib_module_names)
        lstProblems = []
        for strPath in listProjectFiles():
            for objNode in ast.walk(parseFile(strPath)):
                if isinstance(objNode, ast.Import):
                    lstModules = [objAlias.name for objAlias in objNode.names]
                elif isinstance(objNode, ast.ImportFrom) and objNode.level == 0:
                    lstModules = [objNode.module or ""]
                else:
                    continue
                for strModule in lstModules:
                    strTop = strModule.split(".")[0]
                    if strTop not in tplStandardLibrary and strTop not in tplApprovedThirdParty \
                            and strTop not in tplOwnPackages:
                        lstProblems.append("{}: {}".format(os.path.relpath(strPath, strProjectRoot), strModule))
        self.assertEqual(lstProblems, [], "Unapproved imports found")

    def testSqlIsNeverBuiltFromStrings(self):
        lstProblems = []
        for strPath in listProjectFiles():
            for objNode in ast.walk(parseFile(strPath)):
                strFound = None
                if isinstance(objNode, ast.JoinedStr) and objSqlPattern.search(ast.unparse(objNode)):
                    strFound = "f-string"
                elif isinstance(objNode, ast.BinOp) and isinstance(objNode.op, (ast.Add, ast.Mod)) \
                        and objSqlPattern.search(ast.unparse(objNode)):
                    strFound = "+ or %"
                elif isinstance(objNode, ast.Call) and isinstance(objNode.func, ast.Attribute) \
                        and objNode.func.attr == "format" and objSqlPattern.search(ast.unparse(objNode.func.value)):
                    strFound = ".format()"
                if strFound:
                    lstProblems.append("{}:{} SQL built with {}".format(
                        os.path.relpath(strPath, strProjectRoot), objNode.lineno, strFound))
        self.assertEqual(lstProblems, [])

    def testDatabaseCallsInLogicAreInsideTryBlocks(self):
        lstProblems = []
        strLogicFolder = os.path.join(strProjectRoot, "logic")
        for strName in sorted(os.listdir(strLogicFolder)):
            if not strName.endswith(".py"):
                continue

            class TryVisitor(ast.NodeVisitor):
                intDepth = 0

                def visit_Try(self, objNode):
                    self.intDepth += 1
                    for objChild in objNode.body:
                        self.visit(objChild)
                    self.intDepth -= 1
                    for objChild in objNode.handlers + objNode.orelse + objNode.finalbody:
                        self.visit(objChild)

                def visit_Call(self, objNode):
                    strCall = ast.unparse(objNode.func)
                    if self.intDepth == 0 and ("_repository." in strCall or "runTransaction" in strCall):
                        lstProblems.append("logic/{}:{} {}".format(strName, objNode.lineno, strCall))
                    self.generic_visit(objNode)

            TryVisitor().visit(parseFile(os.path.join(strLogicFolder, strName)))
        self.assertEqual(lstProblems, [])

    def testGuiAndLogicNeverRunSqlDirectly(self):
        lstProblems = []
        for strFolder in ("gui", "logic"):
            for strPath in listProjectFiles():
                if not os.path.relpath(strPath, strProjectRoot).startswith(strFolder + os.sep):
                    continue
                for objNode in ast.walk(parseFile(strPath)):
                    if isinstance(objNode, ast.Call) and isinstance(objNode.func, ast.Attribute) \
                            and objNode.func.attr in ("execute", "executemany", "executescript", "connect"):
                        lstProblems.append("{}:{}".format(os.path.relpath(strPath, strProjectRoot), objNode.lineno))
        self.assertEqual(lstProblems, [])

    def testHungarianNamingInApplicationCode(self):
        """Variables, parameters, and self.attributes in app code (not tests) use approved prefixes."""
        lstProblems = self.findNamingProblems(blnIncludeTests=False)
        self.assertEqual(lstProblems, [], "{} naming deviation(s)".format(len(lstProblems)))

    def testHungarianNamingInTestCode(self):
        lstProblems = self.findNamingProblems(blnIncludeTests=True, blnOnlyTests=True)
        self.assertEqual(lstProblems, [], "{} naming deviation(s)".format(len(lstProblems)))

    def findNamingProblems(self, blnIncludeTests, blnOnlyTests=False):
        lstProblems = []
        for strPath in listProjectFiles():
            strRelative = os.path.relpath(strPath, strProjectRoot)
            blnIsTest = strRelative.startswith("tests" + os.sep)
            if (blnIsTest and not blnIncludeTests) or (blnOnlyTests and not blnIsTest):
                continue
            for objNode in ast.walk(parseFile(strPath)):
                lstNames = []
                if isinstance(objNode, ast.arg):
                    lstNames.append(objNode.arg)
                elif isinstance(objNode, ast.Name) and isinstance(objNode.ctx, ast.Store):
                    lstNames.append(objNode.id)
                elif isinstance(objNode, ast.Attribute) and isinstance(objNode.ctx, ast.Store) \
                        and isinstance(objNode.value, ast.Name) and objNode.value.id == "self":
                    lstNames.append(objNode.attr)
                for strName in lstNames:
                    if strName in ("self", "cls", "_") or strName.isupper() or objHungarianPattern.match(strName):
                        continue
                    lstProblems.append("{}:{} '{}'".format(strRelative, objNode.lineno, strName))
        return lstProblems


if __name__ == "__main__":
    unittest.main()
