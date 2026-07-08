# This file is part of the Indico plugins.
# Copyright (C) 2002 - 2026 CERN
#
# The Indico plugins are free software; you can redistribute
# them and/or modify them under the terms of the MIT License;
# see the LICENSE file for more details.
"""
plugin
======

Indico plugin entry-point for the Paybox payment method.

This module defines the two WTForms settings forms (global and per-event) and
the :class:`PayboxPaymentPlugin` class that Indico discovers as the plugin's
entry-point.  Global settings (API URL, merchant credentials, HMAC secret) are
shared across all events, while per-event settings let organisers map their
registration-form fields to the billing data required by the Paybox 3-D Secure
flow.
"""

from datetime import datetime

from flask_pluginengine import current_plugin
from wtforms.fields import StringField, URLField
from wtforms.validators import DataRequired

from indico.core.plugins import IndicoPlugin, url_for_plugin
from indico.modules.events.payment import (
    PaymentPluginMixin,
    PaymentPluginSettingsFormBase,
    PaymentEventSettingsFormBase,
)
from indico.modules.events.registration.util import get_form_registration_data
from indico.util.string import str_to_ascii, remove_accents
from indico.web.forms.validators import UsedIf

from indico_payment_paybox import _
from indico_payment_paybox.blueprint import blueprint
from indico_payment_paybox.paybox import Transaction

# ------------------------------------------------------------------------------
# Global plugin settings
# ------------------------------------------------------------------------------


class PluginSettingsForm(PaymentPluginSettingsFormBase):
    """Global (admin-level) settings form for the Paybox plugin.

    Fields:

    * ``url`` – Base URL of the Paybox HTTP API
      (default: ``https://tpeweb.e-transactions.fr/``).
    * ``site`` – Merchant *site* number assigned by Paybox.
    * ``rang`` – Merchant *rang* (rank) number assigned by Paybox.
    * ``identifiant`` – Merchant identifier assigned by Paybox.
    * ``secret_key`` – HMAC secret key (hex-encoded) used to sign outgoing
      payment requests via SHA-512.
    """

    url = URLField(
        _("API URL"), [DataRequired()], description=_("URL of the Paybox HTTP API.")
    )
    site = StringField(_("Site Paybox"), [DataRequired()], description=_("Site Paybox"))
    rang = StringField(_("Rang Paybox"), [DataRequired()], description=_("Rang Paybox"))
    identifiant = StringField(
        _("Identifiant Paybox"), [DataRequired()], description=_("Identifiant Paybox")
    )
    secret_key = StringField(
        _("Secret key"), [DataRequired()], description=_("Secret key")
    )


# ------------------------------------------------------------------------------
# Specific settings for the plugin for an event
# ------------------------------------------------------------------------------


class EventSettingsForm(PaymentEventSettingsFormBase):
    """Per-event settings form for the Paybox plugin.

    Extends :class:`~indico.modules.events.payment.PaymentEventSettingsFormBase`
    with two fields that tell the plugin which registration-form fields contain
    the registrant's postal address.  Both values are forwarded to Paybox inside
    the ``PBX_BILLING`` XML block, which is required for 3-D Secure v2
    processing.

    Fields:

    * ``zip_code_field`` – HTML ``name`` attribute of the registration-form
      field that holds the registrant's postal/zip code.  Required when the
      plugin is enabled for the event.
    * ``city_field`` – HTML ``name`` attribute of the registration-form field
      that holds the registrant's city.  Required when the plugin is enabled
      for the event.
    """

    zip_code_field = StringField(
        _("Zip code field"),
        [UsedIf(lambda form, _: form.enabled.data), DataRequired()],
        description=_("The HTML name of zip code field."),
    )
    city_field = StringField(
        _("City field"),
        [UsedIf(lambda form, _: form.enabled.data), DataRequired()],
        description=_("The HTML name of city field."),
    )


class PayboxPaymentPlugin(PaymentPluginMixin, IndicoPlugin):
    """Paybox payment plugin for Indico.

    Integrates the Paybox (e-Transactions) payment gateway into Indico's
    event-registration payment workflow via the Paybox System IPN API.

    The plugin is configurable at both global and per-event level through
    :class:`PluginSettingsForm` and :class:`EventSettingsForm` respectively.
    Default settings pre-populate the production API URL and leave merchant
    credentials blank so they must be filled in by an administrator before
    the plugin can be used.

    The key integration point is :meth:`adjust_payment_form_data`, which
    Indico calls just before rendering the payment button.  It:

    1. Retrieves the registrant's personal data and resolves the zip-code
       and city values from the event's registration-form field mapping.
    2. Builds a sanitised, ASCII-safe order reference (``PBX_CMD``) from
       the event ID, registration friendly ID, registrant name, and
       current time.
    3. Constructs a :class:`~indico_payment_paybox.Paybox.Transaction` with
       all required Paybox parameters, including the five callback URLs
       (IPN notify, success, cancel, refuse, wait) generated via
       :func:`~indico.core.plugins.url_for_plugin`.
    4. Computes the HMAC-SHA512 signature and produces the hidden-field HTML
       string that the template embeds in the auto-submit form.
    """

    configurable = True
    settings_form = PluginSettingsForm
    event_settings_form = EventSettingsForm
    default_settings = {
        "method_name": "Paybox",
        "url": "https://tpeweb.e-transactions.fr/",
        "site": "",
        "rang": "",
        "identifiant": "",
        "secret_key": "",
    }
    default_event_settings = {
        "enabled": False,
        "method_name": None,
        "zip_code_field": None,
        "city_field": None,
    }

    @property
    def logo_url(self):
        return url_for_plugin(self.name + ".static", filename="images/logo.png")

    def get_blueprints(self):
        return blueprint

    def adjust_payment_form_data(self, data):
        registration = data["registration"]
        reform = registration.registration_form
        reg_data = get_form_registration_data(reform, registration, management=True)
        zip_code_field = current_plugin.event_settings.get(
            reform.event, "zip_code_field"
        )
        city_field = current_plugin.event_settings.get(reform.event, "city_field")
        lastName = "".join(e for e in registration.last_name if e.isalnum())
        firstName = "".join(e for e in registration.first_name if e.isalnum())
        now = datetime.now()

        # PBX_CMD = Order reference to be customised
        pbx_cmd = (
            str(registration.event_id)
            + ":"
            + str(registration.friendly_id)
            + ":"
            + lastName
            + "_"
            + firstName
            + ":"
            + now.strftime("%H%M%S")
        )
        pbx_cmd = pbx_cmd.replace(" ", "")
        pbx_cmd = str_to_ascii(remove_accents(pbx_cmd))

        pers_data = registration.get_personal_data()
        address1 = pers_data.get("address").replace("\r", " ").replace("\n", " ")
        transaction = Transaction(
            firstname=str_to_ascii(remove_accents(registration.first_name)),
            lastname=str_to_ascii(remove_accents(registration.last_name)),
            address1=address1,
            city=reg_data[city_field],
            zipcode=reg_data[zip_code_field],
            countrycode=pers_data.get("country"),
            pbx_total=int(
                registration.price * 100
            ),  # total of the transaction, in cents (10€ == 1000) (int)
            pbx_porteur=registration.email,  # customer's email address
            pbx_time=now,  # datetime object
            pbx_cmd=pbx_cmd,  # order_reference (str),
            # Currency code for the transaction according to ISO 4217 (numeric code)
            pbx_devise=978,
            pbx_repondre_a=url_for_plugin(
                "payment_paybox.notify", registration.locator.uuid, _external=True
            ),
            pbx_effectue=url_for_plugin(
                "payment_paybox.success", registration.locator.uuid, _external=True
            ),
            pbx_annule=url_for_plugin(
                "payment_paybox.cancel", registration.locator.uuid, _external=True
            ),
            pbx_refuse=url_for_plugin(
                "payment_paybox.refuse", registration.locator.uuid, _external=True
            ),
            pbx_attente=url_for_plugin(
                "payment_paybox.wait", registration.locator.uuid, _external=True
            ),
            settings=self.settings,
        )
        transaction.post_to_paybox()
        form = transaction.construct_html_form()
        data["action"] = transaction.get_action()
        data["html"] = form["fields"]
