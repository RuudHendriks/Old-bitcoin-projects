import sqlite3
import matplotlib.pyplot as plt
import pprint
import settings1 as settings
import time

pp = pprint.PrettyPrinter(indent = 2, width = 79, compact = False)

exchanges = settings.exchanges

print('connecting to db')
conn = sqlite3.connect('1h.db')
c = conn.cursor()

print('getting maxtime')
cursor = c.execute('SELECT MAX(time) FROM usd_btc')
maxtime = cursor.fetchone()[0]
maxtime = time.time()
#mintime = maxtime - 3600
print('maxtime', maxtime)
#cursor = c.execute('SELECT time, exch, last FROM usd_btc WHERE time BETWEEN ? AND ?', [mintime, maxtime])
cursor = c.execute('SELECT time, exch, last FROM usd_btc ORDER BY time DESC')

print('getting all data in db')
exchdic = {'yobi': [], 'btce': [], 'fine': []}
rangelist = []
#ranges = {'h': (60*60), '6h': (6*60*60), 'd': (24*60*60), 'w': (7*24*60*60), 'm': (30*24*60*60), 'y': (365*24*60*60)}
ranges = ['h', '6h', 'd', 'w', 'm', 'y']
times = [(60*60), (6*60*60), (24*60*60), (7*24*60*60), (30*24*60*60), (365*24*60*60)]

print('creating datastructures')
dat = {}
data = {}
for rule in cursor:
	check = 0
	for index, ran in enumerate(ranges):
		if rule[0] > (maxtime - times[index]):
			check = 1
			try:
				dat[ran][rule[1]]['x'].append(rule[0])
				dat[ran][rule[1]]['y'].append(rule[2])
			except:
				try:
					dat[ran].update({rule[1]: {'x': [rule[0]], 'y': [rule[2]]}})
					data[ran].update({rule[1]: {'x': [], 'y': []}})
				except:
					dat.update({ran: {rule[1]: {'x': [rule[0]], 'y': [rule[2]]}}})
					data.update({ran: {rule[1]: {'x': [], 'y': []}}})
					print('created', ran, rule[1])
			if ran not in rangelist:
				rangelist.append(ran)
			break
	if check == 0:
		dat['r'][rule[1]]['x'].append(rule[0])
		dat['r'][rule[1]]['y'].append(rule[2])

print('plotting')
lines = {}
axes = {}
plt.ion()
plt.show()
fig = plt.figure()
for ind, ran in enumerate(rangelist[::-1]):
	print(ran)
	lines.update({ran: {}})
	ax = fig.add_subplot(1, len(rangelist), (ind + 1))
	axes.update({ran: ax})
	# get exchanges from settings, for order preservation
	for exch, coords in dat[ran].items():
		print(exch)
		n, = axes[ran].plot(0,0)
		lines[ran].update({exch: n})
		for no, x in enumerate(coords['x']):
			data[ran][exch]['x'].append(x)
			data[ran][exch]['y'].append(dat[ran][exch]['y'][no])
			lines[ran][exch].set_xdata(data[ran][exch]['x'])
			lines[ran][exch].set_ydata(data[ran][exch]['y'])
		axes[ran].relim()
		axes[ran].autoscale_view(True, True, True)
		axes[ran].legend()
		plt.pause(0.5)



#while True:
#	time.sleep(1)

print('done')
