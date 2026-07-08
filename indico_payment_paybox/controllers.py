# This file is part of the Indico plugins.
# Copyright (C) 2002 - 2026 CERN
#
# The Indico plugins are free software; you can redistribute
# them and/or modify them under the terms of the MIT License;
# see the LICENSE file for more details.
"""
controllers
===========

Indico request-handlers (RH classes) for the five Paybox callback URLs.

Architecture overview
---------------------

All handlers inherit from :class:`RHPayboxIPN`, which contains the shared
logic for looking up the registration from the ``token`` query-string
parameter.  The browser-facing handlers (success, cancel, refuse, wait)
**override** ``_process`` to display a flash message and redirect the
registrant back to their registration form; they do *not* repeat the
transaction-recording logic because Paybox always posts the authoritative
IPN notification to the dedicated ``/ipn`` endpoint independently of the
browser redirect.

``RHPayboxIPN``
    Server-to-server IPN handler.  Validates the incoming POST from Paybox,
    guards against duplicate notifications, maps Paybox error codes to
    :class:`~indico.modules.events.payment.models.transactions.TransactionAction`
    values, and calls :func:`~indico.modules.events.payment.util.register_transaction`
    to persist the result.  CSRF protection is intentionally disabled because
    this endpoint is called by Paybox's servers, not by a browser session.

``RHPayboxSuccess``
    Redirects the registrant after a successful payment, showing an
    informational flash message.

``RHPayboxCancel``
    Redirects the registrant after they cancelled out of the Paybox payment
    page.

``RHPayboxRefuse``
    Redirects the registrant when the card transaction was refused by the
    payment network.

``RHPayboxWait``
    Redirects the registrant when the transaction has been left in a pending
    or on-hold state.

Module-level constants
----------------------

``paybox_transaction_action_mapping``
    Maps the human-readable Paybox status string (as resolved from
    :attr:`~indico_payment_paybox.Paybox.Transaction.RESPONSE_CODES`) to the
    corresponding
    :class:`~indico.modules.events.payment.models.transactions.TransactionAction`
    enum member.

``paybox_transaction_failed``
    Set of Paybox status strings that represent hard failures where no
    transaction should be recorded in Indico (card invalid, connection error,
    etc.).
"""

from flask import flash, redirect, request
from flask_pluginengine import current_plugin
from werkzeug.exceptions import BadRequest

from indico.modules.events.payment.models.transactions import TransactionAction
from indico.modules.events.payment.notifications import notify_amount_inconsistency
from indico.modules.events.payment.util import register_transaction
from indico.modules.events.registration.models.registrations import Registration
from indico.web.flask.util import url_for
from indico.web.rh import RH

from indico_payment_paybox import _
from indico_payment_paybox.paybox import Transaction

paybox_transaction_action_mapping = {
    "Success": TransactionAction.complete,
    "Payment rejected": TransactionAction.reject,
    "Payment on Hold": TransactionAction.pending,
}

paybox_transaction_failed = {
    "Connection failed. Make a new attempt at tpeweb1.paybox.com",
    "Paybox Error. Make a new attempt at tpeweb1.paybox.com",
    "Card Number invalid",
    "site, rang, or identifiant invalid. Connection rejected",
    "Card Expiration Date invalid",
    "Error while creating a subscription",
    "Unrecognized currency",
    "Incorrect amount",
    "Payment already done",
    "Subscriber already known",
    "Unauthorized Card",
    "Incorrect Card Number",
    "Time Out",
    "Reserved",
    "Country Not Supported",
    "3DSecure validation failed",
    "Unrecognized Response Code",
}


class RHPayboxIPN(RH):
    """Process the notification sent by the Paybox"""

    CSRF_ENABLED = False
    registration: Registration | None = None

    def _process_args(self):
        token = request.args["token"]
        self.registration = Registration.query.filter_by(uuid=token).first()
        if not self.registration:
            raise BadRequest

    def _process(self):
        transaction = Transaction()
        notification = transaction.verify_notification(
            request=request, order_total=self.registration.price
        )

        if self._is_transaction_duplicated():
            current_plugin.logger.info(
                "Payment not recorded because transaction was duplicated\n"
                "Data received: %s",
                request.form,
            )
            return

        payment_status = notification.get("status")
        if payment_status in paybox_transaction_failed:
            current_plugin.logger.info(
                "Payment failed (status: %s)\nData received: %s",
                payment_status,
                request.form,
            )
            return

        if payment_status not in paybox_transaction_action_mapping:
            current_plugin.logger.warning(
                "Payment status '%s' not recognized\nData received: %s",
                payment_status,
                request.form,
            )
            return
        if not self._verify_amount():
            return
        register_transaction(
            registration=self.registration,
            amount=float(
                int(request.form["amount"]) / 100
            ),  # total of the transaction, in cents (10€ == 1000) (int)
            currency=self.registration.currency,
            action=paybox_transaction_action_mapping[payment_status],
            provider="paybox",
            data=request.form,
        )

    def _verify_amount(self):
        expected_amount = self.registration.price
        expected_currency = self.registration.currency
        amount = float(int(request.form["amount"]) / 100)
        if expected_amount == amount:
            return True
        current_plugin.logger.warning(
            "Payment doesn't match event's fee: %s %s != %s %s",
            amount,
            expected_currency,
            expected_amount,
            expected_currency,
        )
        notify_amount_inconsistency(self.registration, amount, expected_currency)
        return False

    def _is_transaction_duplicated(self):
        transaction = self.registration.transaction
        if not transaction or transaction.provider != "paybox":
            return False
        return transaction.data["payment_status"] == request.form.get(
            "payment_status"
        ) and transaction.data["txn_id"] == request.form.get("txn_id")


class RHPayboxSuccess(RHPayboxIPN):
    """Confirmation message after successful payment"""

    def _process(self):
        flash(_("Your payment request has been processed."), "success")
        return redirect(
            url_for(
                "event_registration.display_regform",
                self.registration.locator.registrant,
            )
        )


class RHPayboxCancel(RHPayboxIPN):
    """Cancellation message"""

    def _process(self):
        flash(_("You cancelled the payment process."), "info")
        return redirect(
            url_for(
                "event_registration.display_regform",
                self.registration.locator.registrant,
            )
        )


class RHPayboxRefuse(RHPayboxIPN):
    """Refuse message"""

    def _process(self):
        flash(_("The payment is refused."), "warning")
        return redirect(
            url_for(
                "event_registration.display_regform",
                self.registration.locator.registrant,
            )
        )


class RHPayboxWait(RHPayboxIPN):
    """Wait message"""

    def _process(self):
        flash(_("The payment is waited."), "warning")
        return redirect(
            url_for(
                "event_registration.display_regform",
                self.registration.locator.registrant,
            )
        )
