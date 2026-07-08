# This file is part of the Indico plugins.
# Copyright (C) 2002 - 2026 CERN
#
# The Indico plugins are free software; you can redistribute
# them and/or modify them under the terms of the MIT License;
# see the LICENSE file for more details.

"""
indico_payment_paybox
=====================

Root package for the Indico Paybox payment plugin.

This module bootstraps the two package-level singletons that every other
sub-module relies on:

``_``
    A bound gettext callable produced by :func:`indico.util.i18n.make_bound_gettext`
    for the ``payment_paybox`` translation domain.  All user-visible strings in
    the plugin should be wrapped with ``_()`` so they can be extracted and
    translated without touching the surrounding code.

``logger``
    A named :class:`indico.core.logger.Logger` instance (``payment_paybox``).
    Sub-modules import this logger instead of creating their own so that all
    plugin log records share the same channel and can be filtered or routed
    uniformly in Indico's logging configuration.
"""

from indico.util.i18n import make_bound_gettext
from indico.core.logger import Logger

_ = make_bound_gettext("payment_paybox")

logger = Logger.get("payment_paybox")
