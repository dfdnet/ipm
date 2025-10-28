# This is a simple script to convert the output of `fetch_test.js` into CSV.

from datetime import datetime
import sys

digit_map = {
  '۱': '1',
  '۲': '2',
  '۳': '3',
  '۴': '4',
  '۵': '5',
  '۶': '6',
  '۷': '7',
  '۸': '8',
  '۹': '9',
  '۰': '0',
}

last_value = 0
last_time = None
time_format = '%Y-%m-%dT%H:%M:%S'
#print(datetime.now().strftime(time_format))
for line in sys.stdin:
  if not line.startswith('TIME'):
    continue
  convert = ''
  for c in line:
    # Note '+' and ',' was added when the site stops accepting "signatures".
    if c in ['٬', '\n', '+', ',']:
      continue
    if c in digit_map.keys():
      convert += digit_map[c]
    else:
      convert += c
  segments = [s.strip() for s in convert.split('|')]
  #print(f'timestamp:{segments[1]} value:{segments[3]}')
  if last_value == 0:
    last_value = int(segments[3])
    last_time = datetime.strptime(segments[1][:19], time_format)
  else:
    new_value = int(segments[3])
    new_time = datetime.strptime(segments[1][:19], time_format)
    # sometime last_value can even be bigger, perhaps due to a cache effect or something!
    if last_value >= new_value:  
      continue
    else:
      print(f'{new_time},{new_time.timestamp()-last_time.timestamp()},{new_value},{new_value-last_value}')
      last_value = new_value
      last_time = new_time
