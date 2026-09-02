#! /usr/bin/env python3

# This will listen for CDPv2 packets on the given interface(s) and if a matching
# device is found in the config, update the relevant entries with fresh info
#
# This needs to run as root

import yaml
import sqlite3
import re
import json

from datetime import datetime
from scapy.all import *
from scapy.contrib.cdp import *

with open('config.yaml', 'r') as f:
	config = yaml.load(f, Loader=yaml.SafeLoader)

connection = sqlite3.connect(config['database'])
cursor = connection.cursor()

def handle_cdp(packet):
	info = {}
	if packet.haslayer(CDPv2_HDR):
		info['addresses'] = []
		info['src'] = packet.src

		for tlv in packet[CDPv2_HDR].fields["msg"]:
			if isinstance(tlv, CDPMsgDeviceID):
				info['deviceID'] = tlv.val.decode('utf-8')
			elif isinstance(tlv, CDPMsgPlatform):
				info['platform'] = tlv.val.decode('utf-8')
			elif isinstance(tlv, CDPMsgAddr):
				for addr in tlv.addr:
					info['addresses'].append(addr.addr)

		# basic sanity checks:
		#  - the device ID looks like SEP<MAC in uppercase>
		#  - SEP device ID matches the MAC address
		#  - SEP device ID is in the config
		if (
			not re.match('^SEP[0-9,A-F]{12}$', info['deviceID'])
			or info['deviceID'][3:].lower() != re.sub('[:]', '', info['src']).lower()
			or not any(info['deviceID'][3:].lower() in d for d in list(k.lower() for k in config['users']))
		):
			return

		print(
			'[{0}] {1} - {2} - "{3}" - {4}'.format(
				datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
				info['src'],
				info['deviceID'],
				info['platform'],
				','.join(info['addresses'])
			)
		)

		# only update the database if we have at least one IP
		if len(info['addresses']) == 0:
			return

		print(f"received CDP from ", info['deviceID'][3:].lower(), " at IP ", json.dumps(info['addresses']))

		connection = sqlite3.connect(config['database'])
		cursor = connection.cursor()

		try:
			cursor.execute('REPLACE INTO devices("mac", "deviceid", "model", "addresses") VALUES("{0}", "{1}", "{2}", \'{3}\')'.format(
					info['deviceID'][3:].lower(),
					info['deviceID'],
					info['platform'].split(' ')[-1].strip(),
					json.dumps(info['addresses'])
				)
			)
		except sqlite3.OperationalError:
			print(
				'[{0}] database locked'.format(
					datetime.now().strftime("%Y-%m-%d %H:%M:%S")
				)
			)

		connection.commit()
		cursor.close()

if __name__ == "__main__":
	print(f"listening for CDPv2 packets on", ', '.join(config['bind_interfaces']))

	sniff(prn=handle_cdp, iface=config['bind_interfaces'], store=0)
