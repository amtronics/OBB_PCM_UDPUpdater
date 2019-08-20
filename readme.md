PCM UDP Update Tool (AutoUpdate)
======================================
This document describes the source code for the omniLogger (Master) Configuration Tool, hereby referred to as MACT (Master CT)

It uses Python 3.7

Libraries used:
* a
* b
* c

Contents
--------

* Installation_
* `Known limitations`_
* `Usage and API`_
* `Reporting bugs`_
* `More information`_

Installation
------------

Install the SDIST using pip on system Python. Alternatively for testing, install it as editable on the virtualenv using

::

    pip install -e {virtualenv directory}

Known limitations
-----------------

Needs to be populated with the list of limitations
* a
* b
* c


Usage and API
-------------

Call the executable installed as part of the package. The logging level can also be set as an argument.

::

    pyNBUpdate --logging debug --file test.s19 --iplist 192.168.1.10 192.168.1.11
    pyNBUpdate --logging debug --file test.s19 --ipfile "ip.txt"