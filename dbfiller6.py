#!/usr/local/bin/python

import settings1 as settings
import sqlite3
import threading
from multiprocessing import Process
import dbcleaner4 as dbcleaner
import yobi_api08 as yobi_api
import fine_api08 as fine_api
import btce_api07 as btce_api
import time
import pprint
import pandas as pd
import tracemalloc
import gc
import sys

#tracemalloc.start()


pp = pprint.PrettyPrinter(indent = 2, width = 79, compact = False)

md = settings.md
cd = settings.cd
ed = settings.ed
mp = settings.mp
pairs = {}
#for pair in settings.exchanges:
#	pairs.update({pair: []})
exchanges = ['trex', 'krak', 'polo', 'yobi', 'fine']
exchanges = settings.exchanges
addresses = {'trex': 'https://bittrex.com/api/v1.1/public/getmarkets', 'krak': 'https://api.kraken.com/0/public/Ticker?pair=XXBTZUSD,XXBTZEUR,XETHXXBT,DASHXBT,ETHXBT,ETCXBT,LTCXBT,XMRXBT,XRPXBT,ZECXBT', 'gdax': 'https://api.gdax.com/products/btc-usd/ticker', 'polo': 'https://poloniex.com/public?command=returnTicker', 'yobi': 'https://yobit.net/api/3/ticker/ltc_btc-nmc_btc-eth_btc-etc_btc-eth_usd-ltc_usd-btc_usd-dash_btc-dash_usd-ppc_btc-zec_btc', 'fine': 'https://api.bitfinex.com/v1/pubticker/btcusd'}


def get_size(obj, seen=None):
	"""Recursively finds size of objects"""
	size = sys.getsizeof(obj)
	if seen is None:
		seen = set()
	obj_id = id(obj)
	if obj_id in seen:
		return 0
	# Important mark as seen *before* entering recursion to gracefully handle
	# self-referential objects
	seen.add(obj_id)
	if isinstance(obj, dict):
		size += sum([get_size(v, seen) for v in obj.values()])
		size += sum([get_size(k, seen) for k in obj.keys()])
	elif hasattr(obj, '__dict__'):
		size += get_size(obj.__dict__, seen)
	elif hasattr(obj, '__iter__') and not isinstance(obj, (str, bytes, bytearray)):
		size += sum([get_size(i, seen) for i in obj])
	return size


def collecter(exch, tickdata):
	global sleeptimer
	func = eval(exch + '_api' + '.' + exch + '.multitick')
	timer = time.time() + intervals[exch]['interval']
	while timer in sleeptimer:
		timer += 0.000001
	sleeptimer.update({timer: {'exch': exch, 'func': 'collecter'}})
	calltimer(exch, 0, 'update')
	start = time.time()
	data, error = func(cd[exch]['pairs'])
	if data != 0:
		for prim, primdata in data.items():
			if prim not in tickdata:
				tickdata.update({prim: primdata})
			else:
				for sec, secdata in primdata.items():
					if sec not in tickdata[prim]:
						tickdata[prim].update({sec: secdata})
					else:
						for timestamp, data in secdata.items():
							if timestamp not in tickdata[prim][sec]:
								tickdata[prim][sec].update({timestamp: data})
							else:
								tickdata[prim][sec][timestamp].update(data)
	if data == 0 or error == 1:
#		print('collecter error', exch, data)
		calltimer(exch, 0, 'error')
	del data
	del error
	del func
	return
							
def calltimer(exch, unused_tickdata, status = 'correct'):
	global intervals
	global sleeptimer
	global updata
	for exch1, times in updata.items():
		now = time.time()
		lst = list(filter(lambda x: x > (now - 60), times))
		updata[exch1] = lst
	if status == 'correct':
#		print('correcting calltimer', exch, intervals[exch]['interval'])
		if intervals[exch]['interval'] - intervals[exch]['min'] >= intervals[exch]['min']:
			intervals[exch]['interval'] = int((intervals[exch]['interval'] + intervals[exch]['min']) / 2)
			timer = time.time() + 300
			while timer in sleeptimer:
				timer = time.time() + 300
			sleeptimer.update({(timer): {'exch': exch, 'func': 'calltimer'}})
		else:
			intervals[exch]['interval'] = intervals[exch]['min']
		return

	if status == 'error':
		# add scenario for connection failures
		try:
			del updata[exch][-1]
		except:
			pass
#		print('calltimer error', exch, len(updata[exch]), len(sleeptimer), intervals[exch]['interval'], updata[exch][-1], updata[exch][0], time.time())
		deltime = 0
		cont = 0
		for time1, datc in sleeptimer.items():
			if datc['exch'] == exch and datc['func'] == 'calltimer':
				cont = 1
				if time1 < (time.time() + (300 - (intervals[exch]['time']))):
					deltime = time1
#					print('deltime', deltime)
		if deltime != 0:
#			print('deleting deltime')
#			print(sorted(sleeptimer.items()))
			del sleeptimer[deltime]
#			print(sorted(sleeptimer.items()))
			cont = 0
		if cont == 0:
			if len(updata[exch]) > 0:
				maxt = time.time() - updata[exch][0]
				diff = (60 - maxt) 
				interval = ((maxt) / len(updata[exch]))
#				print(maxt, diff, interval)
			else:
				interval = intervals[exch]['interval']
			if interval > 40:
				interval = 40
			if interval > intervals[exch]['min']:
				intervals[exch]['interval'] = interval
			else:
				intervals[exch]['min']
			sleeptimer.update({(time.time() + 300): {'exch': exch, 'func': 'calltimer'}})
		return

	if status == 'update':
		updata[exch].append(time.time())
		return

def updinfo(exch, unused_tickdata):
	global sleeptimer
	print('updating', exch, 'info')
	func = eval(exch + '_api' + '.' + exch + '.info')
	datd = func(md[exch], cd[exch])
	if datd[1] == 1:
		sleeptimer.update({(int(time.time()) + 60): {'exch': exch, 'func': 'updinfo'}})
	else:
		timer = time.time() + 43200
		while timer in sleeptimer:
			timer = time + 43200
		sleeptimer.update({timer: {'exch': exch, 'func': 'updinfo'}})
	return datd[0]

def filler(exch, unused_tickdata):
	global tickdata	
	print('starting filler')
	conn = sqlite3.connect('h.db')
	c = conn.cursor()
	tables = c.execute('SELECT name FROM sqlite_master WHERE type = "table" ORDER BY name').fetchall()
	tables = [i[0] for i in tables]
	for key, val in cd.items():
		for pair, pdat in val['pairs'].items():
			if str(pdat['primary'] + '_' + pdat['secondary']) not in tables:
				print('adding pair to table', str(pdat['primary'] + '_' + pdat['secondary']))
				c.execute('CREATE TABLE ' + str(pdat['primary'] + '_' + pdat['secondary']) + ' (time int, exch text, bid real, ask real, last real, volume real)')
				conn.commit()
	del tables
	temp = tickdata.copy()
	print('filling db', time.time())
	for prim, primdata in temp.items():
		for sec, secdata in primdata.items():
			pair = str(prim + '_' + sec)
			temp2 = secdata.copy()
			inserts = []
			for timestamp, exchdata in temp2.items():
				for exch, datb in exchdata.items():
					inserts.append([timestamp, exch, datb['buy'], datb['sell'], datb['last'], 0])
				if timestamp in tickdata[prim][sec]:
					del tickdata[prim][sec][timestamp]
			c.executemany('insert into ' + pair + ' values (?, ?, ?, ?, ?, ?)', inserts)
#	del temp
	del temp2
	del inserts
	print('stopping filler')
	conn.commit()
	c.close()
	conn.close()
	#Process(target = dbcleaner.dbcleaner).start()

	global threads
	thr = threading.Thread(target = dbcleaner.dbcleaner)
	threads.append(thr)
	thr.start()

	return

def profi(unused_exch, unused_tickdata):
	print('###########################################################')
	print(gc.collect(), gc.get_stats())
#	print((tracemalloc.get_traced_memory()[0] - tracemalloc.get_tracemalloc_memory()), tracemalloc.get_traced_memory(), tracemalloc.get_tracemalloc_memory())
#	print('stats: tickdata;', len(tickdata['usd']['btc']), get_size(tickdata), len(gc.get_referrers(tickdata)), len(gc.get_referents(tickdata)), 'sleeptimer;', len(sleeptimer), get_size(tickdata), len(gc.get_referrers(sleeptimer)), len(gc.get_referents(sleeptimer)), 'updata;', len(updata['fine']), get_size(updata), len(gc.get_referrers(updata)), len(gc.get_referents(updata)), 'threads;', len(threads), get_size(threads), len(gc.get_referrers(threads)), len(gc.get_referents(threads)), 'kill;', len(kill), get_size(kill), len(gc.get_referrers(kill)), len(gc.get_referents(kill)), 'temp;', len(temp), get_size(temp), len(gc.get_referrers(temp)), len(gc.get_referents(temp)))
	print('###########################################################')

temp = {}
tickdata = {}
sleeptimer = {}
updata = {}
threads = []
intervals = settings.intervals

for exch in exchanges:
	updata.update({str(exch): []})
	data = updinfo(exch, 0,)
	md[exch].update(data['md'])
	cd[exch].update(data['cd'])
	timer = time.time() + 0.5
	while timer in sleeptimer:
		timer = time.time() + 0.5
	sleeptimer.update({timer: {'exch': exch, 'func': 'collecter'}})


for exch, data in intervals.items():
	if exch == 'yobi' or exch == 'btce':
		calls = 1
	if exch == 'fine':
		calls = len(cd['fine']['pairs'])
	intervals[exch].update({'interval': int((data['time']/data['calls']) * calls), 'min': ((data['time']/data['calls']) * calls)})
pp.pprint(intervals)
print('time', time.time())

loop = True
start = time.time()
x = start + 600
while loop == True:
	now = time.time()
	if x <= now:
		print('time passed:', int(time.time() - start), 'time:', now, 'x:', x, )	
		sleeptimer.update({time.time(): {'exch': 0, 'func': 'filler'}})
		sleeptimer.update({(time.time() + 30): {'exch': 0, 'func': 'profi'}})
		if start + (60 * 60 * 5 * 1) < now:
			print("Quittin' time.")
			loop = False
		x += 600
		profi(0, 0)
	top = sorted(sleeptimer.items())
	if top[0][0] > now:  
		time.sleep(top[0][0] - now)
#	print('start', x, top[0][1]['exch'], top[0][1]['func'], time.time())
	
	thr = threading.Thread(target = eval(top[0][1]['func']), args = (top[0][1]['exch'], tickdata))
	threads.append(thr)
	thr.start()
	if top[0][0] in sleeptimer:
		del sleeptimer[top[0][0]]
	kill = []
	for num, tr in enumerate(threads):
		if tr.is_alive() != True:
			try:
				tr.join()
				kill.append(num)
			except:
				pass
	for kil in kill:
		try:
			del threads[kil]
		except:
			pass

#	print('end  ', x, top[0][1]['exch'], top[0][1]['func'], time.time())
#	print(sorted(sleeptimer.items()))
print('killing remaining threads ')					
for t in threads:
	t.join(60)
	print('I', end = '')