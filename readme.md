PCM UDP Update Tool (AutoUpdate)
======================================
This is a command line tool written under python 3.5+ which can be used to Flash multiple PCMAlert loggers over UDP with a given srec (.s19) file.

Contents
--------

* Installation_
* `Known limitations`_
* `Usage and API`_
* `Reporting bugs`_
* `More information`_

Installation
------------

* Make Sdist
* Install Sdist


::
    
    python setup.py sdist

    pip install dist/pyNBUpdate***.tar.gz or

    pip install -e {virtualenv directory}

Known limitations
-----------------

Nothing I know of

Usage and API
-------------

The command to run the package is *charlie2*

::

    charlie2  --help

Will show a list of available commands.

The script can be run either wil a list of ip addresses as arguments or with a file containing IP addresses seperated by "CR LF"

::

    charlie2 --logging debug --file test.s19 --iplist 192.168.1.10 192.168.1.11
    charlie2 --logging debug --file test.s19 --ipfile "ip.txt"