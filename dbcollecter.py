import settings1 as settings
import sqlite3
from threading import Thread
import yobi_api06 as yobi_api
import fine_api06 as fine_api
import time
import pprint
import deep

pp = pprint.PrettyPrinter(indent = 2, width = 79, compact = False)


md = settings.md
cd = settings.cd
ed = settings.ed
mp = settings.mp
pairs = {}
for pair in settings.exchanges:
	pairs.update({pair: []})

exchanges = ['trex', 'krak', 'polo', 'yobi', 'fine']
exchanges = settings.exchanges
addresses = {'trex': 'https://bittrex.com/api/v1.1/public/getmarkets', 'krak': 'https://api.kraken.com/0/public/Ticker?pair=XXBTZUSD,XXBTZEUR,XETHXXBT,DASHXBT,ETHXBT,ETCXBT,LTCXBT,XMRXBT,XRPXBT,ZECXBT', 'gdax': 'https://api.gdax.com/products/btc-usd/ticker', 'polo': 'https://poloniex.com/public?command=returnTicker', 'yobi': 'https://yobit.net/api/3/ticker/ltc_btc-nmc_btc-eth_btc-etc_btc-eth_usd-ltc_usd-btc_usd-dash_btc-dash_usd-ppc_btc-zec_btc', 'fine': 'https://api.bitfinex.com/v1/pubticker/btcusd'}


def collecter(top, tickdata, sleeptimer):
	print('start', top[0][1], time.time())
	func = eval(top[0][1] + '_api' + '.' + top[0][1] + '.multitick')
	data = func(cd[top[0][1]]['pairs'])
	for timestamp, data2 in data.items():
		if timestamp in tickdata:
			tickdata[timestamp].update(data2)
		else:
			tickdata.update({timestamp: data2})
	del sleeptimer[top[0][0]]
	now = time.time()
	sleeptimer.update({(now + settings.intervals[top[0][1]]): top[0][1]})
	print('ending', top[0][1], time.time())

loop = True
updinfo = 0
now = time.time()
tickdata = {}
sleeptimer = {}
threads = []

x = 0

while loop == True and x < 6:

	if updinfo < now - 43200:
		for exch in exchanges:
			func = eval(exch + '_api' + '.' + exch + '.info')
			data = func()
			md[exch].update(data['md'])
			cd[exch].update(data['cd'])
			sleeptimer.update({time.time(): exch})
		updinfo = time.time()

	tick = {}

	#get timestamps from ticker functions itself
	#spawn seperate threads at data
	top = sorted(sleeptimer.items())
	now = time.time()
	if top[0][0] > now: 
		time.sleep(top[0][0] - now)
	
	t = Thread(target = collecter, args = (top, tickdata, sleeptimer))
	threads.append(t)
	t.start()
	for process in threads:
		if process.is_alive:
			process.join()

	#if int(now) in tickdata:
	#	tickdata[int(now)].update(tick)
	#else:
	#	tickdata.update({int(now): tick})

#	for last, exch in sorted(sleeptimer.items()):
#		if last + settings.intervals[exch] > time.time(): 
#			time.sleep(last - time.time() + settings.intervals[exch])
#		print(x, exch, time.time())
#		func = eval(exch + '_api' + '.' + exch + '.multitick')
#		data = func(cd[exch]['pairs'])
#		tick.update({exch: data})
#		lastest = last
#		sleeptimer.update({(time.time() + settings.intervals[exch]): exch})
#		break
#	print('deleted')
#	del sleeptimer[lastest]
#	now = time.time()
#	tickdata.update({int(now): tick})
	x += 1

pp.pprint(tickdata)
print(deep.total_size(tickdata))

	

#get info's and build md, cd and settings
#then call each exchange's tick seperately from that info
#and put it into the database

