# Call Mangler

Just enough manglement to make some Cisco IP phones do something. Very much a
work in progress.

## Install and run

Create your own `config.yaml` based on the example. Then create the database,
install requirements and run.

    $ sqlite3 database.sqlite
    sqlite> .read database.sql
    sqlite> .quit
    $ pip install -r requirements.txt
    $ export FLASK_APP=callmangler
    $ flask run --host=0.0.0.0 --port 6970

There should now be a web page at [http://127.0.0.1:6970/manage](http://127.0.0.1:6970/manage).

## Features

This project supports a minimal set of features to get the phones in a workable
state.

  * Update (or install) firmware
  * Phone configuration provisioning
    * Custom wallpaper
    * Limit UI softbuttons
    * A single SIP extension
    * Speeddial buttons (also on extension modules)
    * Phonebook
  * Phone overview
  * Remote rebooting phones
  * Full remote control (virtual keyboard an screen)

## Security

I am not smart enough to implement the hoops we need to jump through to make the
phone want an encrypted "SEPMAC.cnf.xml". Remember that the credentials to get
into the phone via SSH, as well as the SIP credentials, are available in plain
text to, well, anyone with the URL.

If someone smarter than me would be able to implement on-the-fly encryption and
provisioning the keys to the phones, please do! The relevant documentation is
here:

  * [Device Security](https://usecallmanager.nz/itl-file-tlv.html)
  * [enccnf](https://usecallmanager.nz/itl-file-tlv.html#enccnf)

## Configuration sent to the phones

There are many interesting bits in the config file, however this project only
implements exactly what I wanted to have configured on mine. That is:

  - SSH access
  - remote control via the `Execute` endpoint
  - a wallpaper
  - a single SIP extension
  - all other line buttons configurable as speeddial buttons
  - a phone directory with all known extensions
  - additional, custom phone directory entries

I don't think I am interested in much more, so that will be it.

## Keeping track of your phones

The reason why there is a database at all, is to store the phone's current
known state.

The phone's IP address will be updated once when it fetches the config file.
That is, assuming the phone isn't behind NAT. This will be pretty accurate,
usually, but not perfect. To improve accuracy, we can use the
[CDPv2](https://en.wikipedia.org/wiki/Cisco_Discovery_Protocol) packets the
phone is sending.

For this reason, tere a companion thing `cdplistener.py` which needs to run as
root. It will sniff the local network for CDP packets and attempt to get an
updated IP address from there. Probably the database update should happen via
an HTTP API at some point, as `cdplistener.py` and the main process don't
actually need to run on the same L2 network, and thus machine.

## Phone firmware and locales

Depending on the state you receive your phones in, you might need to update the
firmware. Or, if the phone has been erased completely, it might not even have
anything installed anymore, other than a bootloader.

The firmware used to be available through the Cisco website, but as
the phones went EOL, it seems the documentation and firmware has been removed
from there. Luckily, these are still available from the Internet Archive.

  * [CP-7916](https://archive.org/details/20250910_20250910_1830), extract to `firmware/7916`
  * [CP-7942 and CP-7962](https://archive.org/details/20250911_20250911_0843), extract to `firmware/7942-7962`
  * [CP-7945 and CP-7965](https://archive.org/details/20250911_20250911_1148), extract to `firmware/7945-7962`
  * [CP-7975](https://archive.org/details/20250911_20250911_1137), extract to `firmware/7975`
  * [CP-8961](https://archive.org/details/20250910_20250910_1837), extract to `firmware/8961`
  * [Locales for "English - United States"](https://archive.org/details/20250910_20250910_1849) extract to `locale/`

Disclaimer: the files above have not been checked, I did run them on the phones
I have to test them, they worked fine for me.

This project aims to support any 79XX and 89XX phone whose firmware is easily
available. If you find other models and matching firmware, and you find the
configuration this project generates works, let me know and I will add them!
