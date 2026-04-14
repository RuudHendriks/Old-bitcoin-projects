import sqlite3
import time
import pandas
import pprint
pp = pprint.PrettyPrinter(indent = 2, width = 79, compact = False)

import settings1 as settings


def dbcleaner():
	for ind, ran in enumerate(settings.dbtimers['ranges']):
		print(ind, ran)
		window = settings.dbtimers['time'][ind]
		windowresolution = settings.dbtimers['time'][ind] - 1
		mindiff = settings.dbtimers['percentages'][ind]
		conn = sqlite3.connect(ran + '.db')
		c = conn.cursor()
		conn2 = sqlite3.connect(settings.dbtimers['ranges'][ind + 1] + '.db')
		c2 = conn2.cursor()
		conn3 = sqlite3.connect(ran + '-diff.db')
		c3 = conn3.cursor()
		try:
			cursor = c.execute('SELECT MIN(time) FROM usd_btc')
			maxtime = cursor.fetchone()[0]
		except:
			print('failed to find db:', ran)
			maxtime = None
			continue
		now = time.time()
		print('filtering db:', ran, ind, 'for writing to db:', settings.dbtimers['ranges'][ind + 1], settings.dbtimers['resolution'][ind + 1], 'maxtime:', maxtime, 'now:', now, 'update:', settings.dbtimers['update'][ind])
		if maxtime == None or maxtime > (now - settings.dbtimers['time'][ind] - settings.dbtimers['resolution'][ind]):
			print('breaking', maxtime, now, settings.dbtimers['time'][ind])
			break
		cursor = c.execute('SELECT name FROM sqlite_master WHERE type = "table" ORDER BY name')
		tables = cursor.fetchall()
		for pair in tables:
			tickdata = {}
			query = 'SELECT time, exch, last, bid, ask, volume from ' + str(pair[0]) + ' ORDER BY "time" ASC'
			cursor = c.execute(query)
			data = cursor.fetchall()
			c3.execute('CREATE TABLE IF NOT EXISTS ' + pair[0] + '(time int, exch text, bid real, ask real, last real, volume real)')
			temp = 0
			print('checking diffs', pair[0], data[-1][0] - data[0][0], settings.dbtimers['resolution'][ind], settings.dbtimers['time'][ind], len(data))
			numbers = {}
			for exch in settings.exchanges:
				numbers.update({exch: {'time': [], 'last': [], 'bid': [], 'ask': []}})

			vals = {}
			lines = {}
			times = {}
			diffs = []
			frames = 0
			for line, point in enumerate(data):
				if point[1] not in vals:
					vals.update({point[1]: [0, ]})
					lines.update({point[1]: [0, ]})
					times.update({point[1]: [0, ]})
				if point[2] != 0 and point[0] >= times[point[1]][-1] + settings.dbtimers['update'][ind + 1]:
					frames += 1
					lines[point[1]].append(line)
					vals[point[1]].append(point[2])
					times[point[1]].append(point[0])
					while len(times[point[1]]) > 0 and times[point[1]][0] < point[0] - settings.dbtimers['time'][ind]:
						del vals[point[1]][0]
						del lines[point[1]][0]
						del times[point[1]][0]
					if len(vals[point[1]]) > 1 and max(vals[point[1]]) / min(vals[point[1]]) >= settings.dbtimers['percentages'][ind]:
						if len(diffs) > 0 and diffs[-1][1] > lines[point[1]][0]:
							diffs[-1][1] = lines[point[1]][-1]
						else:
							diffs.append([lines[point[1]][0], lines[point[1]][-1]])

				if point[2] <= 0:
					continue
				if point[0] >= now - settings.dbtimers['time'][ind]:
	#				print(settings.dbtimers['time'][ind], 'limit reached', point[0])
					break
				if len(numbers[point[1]]['time']) > 0 and point[0] > numbers[point[1]]['time'][0] + (settings.dbtimers['resolution'][ind + 1] - 1):
					avgtime = int(sum(numbers[point[1]]['time']) / len(numbers[point[1]]['time']))
					if avgtime not in tickdata:
						tickdata.update({avgtime: {point[1]: {'last': (sum(numbers[point[1]]['last']) / len(numbers[point[1]]['last'])), 'bid': (sum(numbers[point[1]]['bid']) / len(numbers[point[1]]['bid'])), 'ask': (sum(numbers[point[1]]['ask']) / len(numbers[point[1]]['ask']))}}})
					else:
						tickdata[avgtime].update({point[1]: {'last': (sum(numbers[point[1]]['last']) / len(numbers[point[1]]['last'])), 'bid': (sum(numbers[point[1]]['bid']) / len(numbers[point[1]]['bid'])), 'ask': (sum(numbers[point[1]]['ask']) / len(numbers[point[1]]['ask']))}})
					numbers[point[1]] = {'time': [], 'last': [], 'bid': [], 'ask': []}
				numbers[point[1]]['time'].append(point[0])
				numbers[point[1]]['last'].append(point[2])
				numbers[point[1]]['bid'].append(point[3])
				numbers[point[1]]['ask'].append(point[4])
				temp = point[0]
			print('diffchecker found this many diffs:', len(diffs), frames)
			insert3 = []
			for diff in diffs:
				x = diff[0]
				while x <= diff[1]:
		#			c3.execute('insert into ' + pair[0] + ' values (?, ?, ?, ?, ?, ?)', data[x])
					insert3.append(data[x])
					x += 1
					print('A', end = '')
			c3.executemany('insert into ' + pair[0] + ' values (?, ?, ?, ?, ?, ?)', insert3)
			print('B', end = '')
			c2.execute('CREATE TABLE IF NOT EXISTS ' + pair[0] + '(time int, exch text, bid real, ask real, last real, volume real)')
			print('C', end = '')
			insert2 = []
			for point, val in sorted(tickdata.items()):
				for exch, data in val.items():
					print('D', end = '')
		#			c2.execute('insert into ' + pair[0] + ' values (?, ?, ?, ?, ?, ?)', [point, exch, data['bid'], data['ask'], data['last'], 0])
					insert2.append([point, exch, data['bid'], data['ask'], data['last'], 0])
			print('E', end = '')
			c2.executemany('insert into ' + pair[0] + ' values (?, ?, ?, ?, ?, ?)', insert2)
			print('F', end = '')
	#		print("cursor below returns a lot of locked db errors, fix these")
			cursor = c.execute('DELETE from ' + pair[0] + ' WHERE time <= ' + str(temp))
	#		print('deleted', pair[0], 'temp', temp)
		print('G', end = '')
		conn.commit()
		c.execute('VACUUM')
		conn3.commit()
		c3.close()
		conn3.close()
		conn2.commit()
		c2.close()
		conn2.close()
		c.close()
		conn.close()
		if ind >= len(settings.dbtimers['ranges']) - 2:
			break

dbcleaner()