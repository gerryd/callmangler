# Call Mangler

Just enough manglement to make some Cisco IP phones do something.
Very much a work in progress.

    $ pip install -r requirements.txt
    
    $ export FLASK_APP=callmangler
    $ flask run --host=0.0.0.0

You will need to add files to `firmware/` and `locales/`, but I don't
know where to get them from yet.

The phone's IP address will be updated once when it fetches the config file.
That is, assuming the phone isn't behind NAT.

There is also a companion thing `cdplistener.py` which needs to run as root. It
will sniff the local network for CDP packets and attempt to get an updated IP
address from there. Probably the database update should happen via an HTTP API
at some point, as `cdplistener.py` and the main process probably won't run on
the same network, and thus machine.