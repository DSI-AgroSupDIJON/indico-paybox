# This file is part of the Indico plugins.
# Copyright (C) 2002 - 2026 CERN
#
# The Indico plugins are free software; you can redistribute
# them and/or modify them under the terms of the MIT License;
# see the LICENSE file for more details.

"""
blueprint
=========

Flask/Indico URL blueprint for the Paybox payment plugin.

All Paybox callback endpoints share the prefix::

    /event/<event_id>/registrations/<reg_form_id>/payment/response/paybox

Five routes are registered:

``/cancel``  (GET, POST) → :class:`~indico_payment_paybox.controllers.RHPayboxCancel`
    Shown to the registrant when they abandon the payment page.

``/success``  (GET, POST) → :class:`~indico_payment_paybox.controllers.RHPayboxSuccess`
    Shown to the registrant after a successful card authorisation.

``/refuse``  (GET, POST) → :class:`~indico_payment_paybox.controllers.RHPayboxRefuse`
    Shown to the registrant when the payment is declined by the card network.

``/wait``  (GET, POST) → :class:`~indico_payment_paybox.controllers.RHPayboxWait`
    Shown to the registrant when the payment is left in a pending/hold state.

``/ipn``  (POST only) → :class:`~indico_payment_paybox.controllers.RHPayboxIPN`
    Server-to-server Instant Payment Notification (IPN) endpoint.  Paybox
    calls this URL asynchronously to report the authoritative transaction
    outcome; the handler verifies the notification and records a transaction
    in Indico's payment layer.

The blueprint is an :class:`indico.core.plugins.IndicoPluginBlueprint` instance
named ``"payment_paybox"`` and is returned by
:meth:`~indico_payment_paybox.plugin.PayboxPaymentPlugin.get_blueprints`.
"""

from indico.core.plugins import IndicoPluginBlueprint

from indico_payment_paybox.controllers import (
    RHPayboxCancel,
    RHPayboxIPN,
    RHPayboxSuccess,
    RHPayboxRefuse,
    RHPayboxWait,
)

blueprint = IndicoPluginBlueprint(
    "payment_paybox",
    __name__,
    url_prefix=(
        "/event/<int:event_id>/registrations/<int:reg_form_id>/payment/response/paybox"
    ),
)

blueprint.add_url_rule("/cancel", "cancel", RHPayboxCancel, methods=("GET", "POST"))
blueprint.add_url_rule("/success", "success", RHPayboxSuccess, methods=("GET", "POST"))
blueprint.add_url_rule("/refuse", "refuse", RHPayboxRefuse, methods=("GET", "POST"))
blueprint.add_url_rule("/wait", "wait", RHPayboxWait, methods=("GET", "POST"))
# Used by Paybox to send an asynchronous notification for the transaction
# (pending, successful, etc)
blueprint.add_url_rule("/ipn", "notify", RHPayboxIPN, methods=("POST",))
