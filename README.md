# Paybox Payment Plugin

This plugin provides a Paybox payment option for Indico's payment module.

When used, the user will be sent to Paybox to make the payment, and afterwards
they are manually sent back to Indico. It relies on Paybox's IPN payment
notification for Indico to automatically mark the registrant as paid once the
payment has been made and processed by Paybox.

Paybox requires you to specify the "Address", "Zip Code", "City" and "Country" fields separately.
On the registration form, it is necessary to insert two new fields: "City" and "Zip Code".
In the plugin settings, the machine names of these fields must be specified.

The store return on Verifone must be set to “manual”. In "automatic" the return displays
a message where the payment is not made because all the code has not had time to be executed.

This plugin was produced from a copy of the payment_paypal plugin on its 3.3 version.
The product code corresponds to a specific need and is not optimal.
Only the "fr_FR" and "en_GB" translations have been made.

##  The parameters that must be customised in the code.
indico_payment_paybox/plugin.py line 108 : **pbx_cmd** _Order reference to be customised_

indico_payment_paybox/plugin.py line 138 : **pbx_devise** _Currency code for the transaction according to ISO 4217 (numeric code)_

indico_payment_paybox/Paybox.py line 116 : **PBX_LANGUE** _3 Chars. payment language. GBR for English, FRA for French_

## The file ressource can be customised
The Paybox pubkey : indico_payment_paybox/certificat/pubkey.pem

The Logo : indico_payment_paybox/static/images/logo.png

## Changelog

### 3.3.3

- Update comments and files structure

### 3.0

- Initial release for Indico 3.0
