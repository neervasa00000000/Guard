import json, csv
o=json.load(open('recompute_out.json'))
w=csv.writer(open('second_release_like_for_like_census_2010.csv','w',newline=''))
w.writerow(['first_rule','second_rule','second_cell','bits_first','bits_second','bits_total','bits_added'])
for k,v in o['B'].items():
    rule,cell=k.split('|'); a,b=rule.split('->')
    w.writerow([a,b,{'same_font_16':'DejaVuSans 16','new_font_LibSans16':'LiberationSans 16'}[cell],v['first'],v['second'],v['total'],v['added']])
w=csv.writer(open('cross_cell_census_2010.csv','w',newline='')); w.writerow(['defence','mean','sd_over_cells','min','q25','median','q75','max'])
for k,v in o['A'].items(): w.writerow([k,v['mean'],v['sd'],v['min'],v['q25'],v['median'],v['q75'],v['max']])
w=csv.writer(open('random_pad_support_census_2010.csv','w',newline='')); w.writerow(['support','releases','bits'])
for k,v in o['C'].items():
    s,r=k.split('_r'); w.writerow(['{'+s[1:].replace('..',',...,')+'}',r,v])
w=csv.writer(open('merge_extremes_bits_full.csv','w',newline='')); w.writerow(['C','plain_bits','merged_bits'])
for C in (8,32,64): w.writerow([C]+o[f'E{C}'])
