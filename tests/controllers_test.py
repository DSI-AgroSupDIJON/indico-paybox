# This file is part of the Indico plugins.
# Copyright (C) 2002 - 206 CERN
#
# The Indico plugins are free software; you can redistribute
# them and/or modify them under the terms of the MIT License;
# see the LICENSE file for more details.

"""`indico_payment_paybox.controllers` unit and integration tests."""

# pylint: disable=protected-access

from unittest.mock import MagicMock

import pytest
from flask import request

from indico.modules.events.payment.models.transactions import PaymentTransaction

from indico_payment_paybox.controllers import RHPayboxIPN
from indico_payment_paybox.plugin import PayboxPaymentPlugin


@pytest.mark.usefixtures("request_context")
@pytest.mark.parametrize(
    ("amount", "expected"),
    (
        ("1337", True),
        ("1000", False),
    ),
)
def test_ipn_verify_amount(mocker, amount, expected):
    nai = mocker.patch("indico_payment_paybox.controllers.notify_amount_inconsistency")
    rh = RHPayboxIPN()
    rh.event = MagicMock(id=1)
    rh.registration = MagicMock()
    rh.registration.price = 13.37
    rh.registration.currency = "EUR"
    request.form = {"amount": amount}
    with PayboxPaymentPlugin.instance.plugin_context():
        assert rh._verify_amount() == expected
        assert nai.called == (not expected)


@pytest.mark.usefixtures("request_context")
@pytest.mark.parametrize(
    ("txn_id", "payment_status", "expected"),
    (
        ("12345", "Completed", True),
        ("12345", "Pending", False),
        ("123456", "Completed", False),
        ("123456", "Pending", False),
    ),
)
def test_ipn_is_transaction_duplicated(txn_id, payment_status, expected):
    request.form = {"payment_status": "Completed", "txn_id": "12345"}
    rh = RHPayboxIPN()
    rh.registration = MagicMock()
    rh.registration.transaction = None
    assert not rh._is_transaction_duplicated()
    transaction = PaymentTransaction(
        provider="paybox", data={"payment_status": payment_status, "txn_id": txn_id}
    )
    rh.registration.transaction = transaction
    assert rh._is_transaction_duplicated() == expected


@pytest.mark.usefixtures("request_context")
@pytest.mark.parametrize(
    "fail",
    (
        "verify",  # signature/amount verification fails inside verify_notification
        "dup_txn",  # transaction is a duplicate
        "failed_status",  # Paybox returned a failure response code
        "unknown_status",  # Paybox returned a status we don't know how to handle
        "amount_mismatch",  # amount doesn't match the registration price
        None,  # nominal successful payment
    ),
)
def test_ipn_process(mocker, fail):
    rt = mocker.patch("indico_payment_paybox.controllers.register_transaction")
    transaction = mocker.patch("indico_payment_paybox.controllers.Transaction")
    nai = mocker.patch("indico_payment_paybox.controllers.notify_amount_inconsistency")
    # Paybox verifies the notification locally (RSA cert + HMAC); a failure raises.
    if fail == "verify":
        transaction.return_value.verify_notification.side_effect = AssertionError
    else:
        status = {
            "failed_status": "Card Number invalid",
            "unknown_status": "Foobar",
        }.get(fail, "Success")
        transaction.return_value.verify_notification.return_value = {"status": status}
    rh = RHPayboxIPN()
    rh._is_transaction_duplicated = lambda: fail == "dup_txn"
    rh.registration = MagicMock()
    rh.registration.price = 13.37
    rh.registration.currency = "EUR"
    # amount is in cents; 1337 == 13.37 EUR matches the price, anything else is
    # a mismatch
    amount = "1000" if fail == "amount_mismatch" else "1337"
    request.form = {"payment_status": "Success", "txn_id": "12345", "amount": amount}
    with PayboxPaymentPlugin.instance.plugin_context():
        if fail == "verify":
            with pytest.raises(AssertionError):
                rh._process()
        else:
            rh._process()
        assert transaction.return_value.verify_notification.called
        assert rt.called == (fail is None)
        assert nai.called == (fail == "amount_mismatch")
