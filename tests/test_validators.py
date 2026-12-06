"""
test_validators.py — Tests for validation/validators.py.

Run from the project folder:
    python3 -m unittest discover -s tests -t . -v

Validators are pure functions (no database), so these tests are fast and
check both what is accepted (and how it is cleaned) and what is rejected.
"""

import unittest

import config
from validation import validators


class TestTextValidators(unittest.TestCase):

    def testRequiredTextIsTrimmed(self):
        self.assertEqual(validators.validateRequiredText("  Avery  ", "First Name"), ("Avery", ""))

    def testRequiredTextRejectsEmptyAndWhitespace(self):
        for strValue in ("", "    ", None, "\t\n"):
            strClean, strError = validators.validateRequiredText(strValue, "First Name")
            self.assertEqual(strClean, "")
            self.assertIn("First Name is required", strError)

    def testRequiredTextRejectsTooLong(self):
        strError = validators.validateRequiredText("A" * 101, "Last Name")[1]
        self.assertIn("100 characters or fewer", strError)
        self.assertEqual(validators.validateRequiredText("A" * 100, "Last Name")[1], "")

    def testApostrophesAndSpecialCharactersAreAllowed(self):
        self.assertEqual(validators.validateRequiredText("O'Brien", "Last Name"), ("O'Brien", ""))
        self.assertEqual(validators.validateRequiredText("José-María", "First Name")[1], "")

    def testOptionalTextBlankBecomesNone(self):
        self.assertEqual(validators.validateOptionalText("   ", "Company"), (None, ""))
        self.assertEqual(validators.validateOptionalText(" Acme ", "Company"), ("Acme", ""))

    def testChoiceMustBeInList(self):
        self.assertEqual(validators.validateChoice("Business", config.tplCustomerTypes, "Type"),
                         ("Business", ""))
        self.assertNotEqual(validators.validateChoice("business", config.tplCustomerTypes,
                                                      "Type")[1], "")
        self.assertNotEqual(validators.validateChoice("", config.tplCustomerTypes, "Type")[1], "")


class TestContactValidators(unittest.TestCase):

    def testValidEmailsAreLowercased(self):
        for strEmail, strExpected in (
            ("Avery@Example.com", "avery@example.com"),
            ("  o'brien@example.co.uk ", "o'brien@example.co.uk"),
            ("first.last+crm@sub.example.org", "first.last+crm@sub.example.org"),
        ):
            self.assertEqual(validators.validateEmail(strEmail), (strExpected, ""))

    def testInvalidEmailsAreRejected(self):
        for strEmail in ("", "avery", "avery@", "@example.com", "avery@example",
                         "avery example@example.com", "avery@@example.com",
                         "avery..x@example.com", "avery@example.c"):
            self.assertNotEqual(validators.validateEmail(strEmail)[1], "", strEmail)

    def testPhoneFormatsAreStandardized(self):
        for strPhone in ("9315550123", "931-555-0123", "(931) 555-0123", "931.555.0123",
                         "+1 931 555 0123", "1-931-555-0123"):
            self.assertEqual(validators.validatePhone(strPhone), ("(931) 555-0123", ""), strPhone)

    def testInvalidPhonesAreRejected(self):
        for strPhone in ("", "555-0123", "93155501234", "931-555-012a", "call me",
                         "2-931-555-0123"):
            self.assertNotEqual(validators.validatePhone(strPhone)[1], "", strPhone)

    def testStateCodes(self):
        self.assertEqual(validators.validateState(" tn "), ("TN", ""))
        self.assertEqual(validators.validateState("DC"), ("DC", ""))
        for strState in ("", "XX", "Tennessee", "T"):
            self.assertNotEqual(validators.validateState(strState)[1], "", strState)
        self.assertEqual(len(config.tplUsStates), 51)

    def testZipCodes(self):
        self.assertEqual(validators.validateZipCode("38501"), ("38501", ""))
        self.assertEqual(validators.validateZipCode("38501-1234"), ("38501-1234", ""))
        self.assertEqual(validators.validateZipCode("385011234"), ("38501-1234", ""))
        self.assertEqual(validators.validateZipCode("02134"), ("02134", ""))
        for strZip in ("", "3850", "385012", "38501-12", "ABCDE", "38501 1234"):
            self.assertNotEqual(validators.validateZipCode(strZip)[1], "", strZip)


class TestDateAndMoneyValidators(unittest.TestCase):

    def testValidDatesBecomeIso(self):
        self.assertEqual(validators.validateDate("12/01/2026", "Quote Date"), ("2026-12-01", ""))
        self.assertEqual(validators.validateDate("2/9/2026", "Quote Date"), ("2026-02-09", ""))
        self.assertEqual(validators.validateDate("02/29/2028", "Quote Date"), ("2028-02-29", ""))

    def testInvalidDatesAreRejected(self):
        for strDate in ("", "2026-12-01", "02/30/2026", "13/01/2026", "12/01/26",
                        "02/29/2026", "tomorrow"):
            self.assertNotEqual(validators.validateDate(strDate, "Quote Date")[1], "", strDate)

    def testValidMoney(self):
        self.assertEqual(validators.validateMoney("1250", "Amount"), (1250.0, ""))
        self.assertEqual(validators.validateMoney("$1,234.50", "Amount"), (1234.5, ""))
        self.assertEqual(validators.validateMoney("0.99", "Amount"), (0.99, ""))
        self.assertEqual(validators.validateMoney("0", "Cost", blnAllowZero=True), (0.0, ""))

    def testInvalidMoney(self):
        for strMoney in ("", "-5", "-0.01", "abc", "12.345", "1,23", "$", "1.2.3"):
            self.assertNotEqual(validators.validateMoney(strMoney, "Amount")[1], "", strMoney)
        self.assertIn("greater than $0.00", validators.validateMoney("0.00", "Amount")[1])

    def testApprovedYearRange(self):
        """Phase 9 DEFECT-03: only years 2000-2099 are accepted."""
        for strDate in ("01/01/2000", "12/31/2025", "12/31/2099"):
            self.assertEqual(validators.validateDate(strDate, "Quote Date")[1], "", strDate)
        for strDate in ("12/31/1999", "01/01/2100", "01/01/0001", "01/01/9999"):
            self.assertIn("must be between 01/01/2000 and 12/31/2099",
                          validators.validateDate(strDate, "Quote Date")[1], strDate)

    def testLookAlikeDigitsAreNormalizedOtherScriptsRejected(self):
        """Phase 9 DEFECT-01: full-width digits are converted; other non-0-9 digits are rejected."""
        self.assertEqual(validators.validateZipCode("３８５０１"), ("38501", ""))
        self.assertEqual(validators.validatePhone("（９３１）５５５－０１００"), ("(931) 555-0100", ""))
        self.assertEqual(validators.validateMoney("＄１，２５０．５０", "Amount"), (1250.5, ""))
        self.assertEqual(validators.validateDate("１２/０１/２０２６", "Quote Date"), ("2026-12-01", ""))
        for strZip in ("٣٨٥٠١", "३८५०१"):                       # Arabic-Indic and Devanagari digits
            self.assertIn("ZIP code must be 5 digits", validators.validateZipCode(strZip)[1], strZip)
        self.assertNotEqual(validators.validateMoney("١٢٣", "Amount")[1], "")
        self.assertNotEqual(validators.validatePhone("٩٣١٥٥٥٠١٠٠")[1], "")

    def testApprovedMoneyMaximum(self):
        """Phase 9 DEFECT-02: amounts above $9,999,999.99 are rejected with a clear message."""
        self.assertEqual(validators.validateMoney("9,999,999.99", "Amount"), (9999999.99, ""))
        self.assertEqual(validators.convertDollarsToCents(9999999.99), 999999999)
        for strMoney in ("10,000,000", "9999999.991", "99999999999999999999"):
            self.assertNotEqual(validators.validateMoney(strMoney, "Amount")[1], "", strMoney)
        self.assertIn("cannot be more than $9,999,999.99", validators.validateMoney("10000000", "Amount")[1])

    def testCentsConversionAndFormatting(self):
        self.assertEqual(validators.convertDollarsToCents(19.99), 1999)
        self.assertEqual(validators.convertDollarsToCents(1234.5), 123450)
        self.assertEqual(validators.convertDollarsToCents(0.1 + 0.2), 30)
        self.assertEqual(validators.convertCentsToDollars(123450), 1234.5)
        self.assertEqual(validators.formatCurrency(1234.5), "$1,234.50")
        self.assertEqual(validators.formatCentsAsCurrency(0), "$0.00")

    def testDisplayFormatting(self):
        self.assertEqual(validators.formatIsoDateForDisplay("2026-12-01"), "12/01/2026")
        self.assertEqual(validators.formatTimestampForDisplay("2026-12-01 16:09:00"),
                         "12/01/2026 04:09 PM")
        strNow = validators.getCurrentTimestamp()
        self.assertRegex(strNow, r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


if __name__ == "__main__":
    unittest.main()
