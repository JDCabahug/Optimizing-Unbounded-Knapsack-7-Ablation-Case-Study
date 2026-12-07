"""Build items.csv (150 sari-sari SKUs) from the DTI BNPC SRP bulletin effective 11 May 2026.
Only Mindanao-applicable, non-supermarket-only SKUs. cost = round(SRP); profit = round(cost * MARKUP[category]).
MARKUP values are ASSUMPTIONS: replace them with what you observe in Davao sari-sari stores."""
import csv, random
from math import gcd
from functools import reduce

MARKUP = {"sardines":.12,"milk":.20,"coffee":.25,"bread":.15,"noodles":.20,"salt":.40,"water":.25,
          "laundry":.15,"candles":.50,"canned_meat":.12,"condiments":.30,"soap":.20,"batteries":.10}

D = {
"sardines":[("Saba Sardines 155g",21.50),("Atami Sardines Regular Lid 155g",22.50),("Mikado Sardines Regular Lid 155g",22.50),
 ("King Cup Sardines 155g",18.00),("Mariko Sardines 155g",23.75),("Sallenas Sardines 155g",24.75),("Atami Sardines EOC 155g",23.25),
 ("Mikado Sardines EOC 155g",23.25),("555 Sardines Bonus Pack 155g",20.50),("Lucky 7 Sardines 155g",20.50),("Toyo Sardines Bonus Green EOC 155g",20.00)],
"milk":[("Jersey Condensed Creamer 390g",44.50),("Angel Filled Milk 370mL",48.00),("Bear Brand Powdered Milk 135g",50.00),
 ("Birch Tree Full Cream Milk 150g",70.75),("Jersey Fortified Powdered Milk Drink 300g",96.25)],
"coffee":[("Cafe Puro 3in1 17g",4.70),("Blend 45 3in1 18g",5.50),("San Mig Coffee 3in1 20g",7.50),("Nescafe Original 3in1 20g",7.75),
 ("Kopiko Black 30g",8.50),("Great Taste Original Twin Pack 33g",10.00)],
"bread":[("Pinoy Pandesal 250g",27.25),("Pinoy Tasty 450g",44.00)],
"noodles":[("Payless Instant Mami 55g",7.50),("Quick Chow Instant Mami 55g",7.75),("Ho-Mi Instant Mami 55g",9.00)],
"salt":[("Lasap Rock Salt 250g",7.50),("Lasap Rock Salt 500g",13.50),("Lasap Rock Salt 1kg",25.00),("Fidel Coarse Salt 250g",11.75),
 ("Fidel Coarse Salt 500g",22.50),("Lasap Iodized Salt 100g",4.75),("Lasap Iodized Salt 250g",9.75),("Lasap Iodized Salt 500g",17.25),
 ("Lasap Iodized Salt 1kg",31.50),("Fidel Refined Salt 250g",12.25),("Fidel Refined Salt 500g",23.25),("Fidel Free Flowing Salt 250g",13.50),
 ("Fidel Free Flowing Salt 500g",25.50)],
"water":[("SM Bonus Distilled 325mL",6.50),("Wilkins Distilled 330mL",12.00),("Absolute Distilled 350mL",12.00),("SM Bonus Distilled 500mL",8.50),
 ("Absolute Distilled 500mL",16.75),("Wilkins Distilled 500mL",17.00),("Wilkins Distilled 1L",25.00),("Absolute Distilled 1L",25.00),
 ("SM Bonus Purified 300mL",5.00),("Magnolia Pure 355mL",8.50),("Refresh Purified 500mL",6.75),("Natures Spring Purified 500mL",10.50),
 ("Magnolia Pure 500mL",10.50),("Wilkins Pure 500mL",11.00),("Natures Spring Purified 1L",16.50),("Wilkins Pure 1L",18.00),("Magnolia Pure 1L",19.50),
 ("Supersavers Natures Pure Mineralized 330mL",7.15),("Hidden Spring Mineralized 330mL",8.80),("Viva Mineralized 330mL",10.00),
 ("Refresh Mineralized 350mL",6.60),("Summit Mineralized 350mL",10.00),("Refresh Mineralized 500mL",9.15),("Supersavers Natures Pure Mineralized 500mL",8.70),
 ("Robinsons Mineralized 500mL",10.45),("Hidden Spring Mineralized 500mL",12.10),("Viva Mineralized 500mL",13.00),("Summit Mineralized 500mL",12.00),
 ("Viva Mineralized 1L",19.00),("Summit Mineralized 1L",19.50)],
"laundry":[("Tide Bar Original 380g",24.00),("Champion Bar 370g",25.00),("Bonux Bar 380g",21.00),("Surf Bar Power Bula Blue 360g",23.25),
 ("Surf Bar Kalamansi/Tawas 360g",24.50),("Speed Long Bar 370g",25.75),("Sulit Bar 330g",21.00),("Bareta Bar 330g",21.75)],
"candles":[("Manila Wax Sperma 10pc #02",54.11),("Export Candles 20pc #03",39.00),("5-Star Esperma 20pc #03",54.25),("Manila Wax Sperma 20pc #03",64.72),
 ("Manila Wax Sperma 20pc #04",47.74),("Export Candles 20pc #05",60.50),("Export Candles 20pc #06",85.00),("5-Star Esperma 25pc #06",115.50),
 ("Export Candles 12pc #08",60.50),("5-Star Esperma 5pc #08",150.25),("Export Candles 10pc #10",72.75),("Export Candles 10pc #12",72.75),
 ("5-Star Esperma 4pc #14",36.25),("Manila Wax Sperma 4pc #14",54.10),("Export Candles 8pc #14",72.75),("Export Candles 4pc #16",36.25),
 ("Manila Wax Sperma 2pc #16",59.41),("Export Candles 4pc #18",48.50),("Export Candles 4pc #19",97.00),("Export Candles 2pc #20x2",66.75),
 ("Export Candles 4pc #20x4",121.50),("5-Star Esperma 2pc #22",117.75),("Liwanag Esperma 20pc #05",109.75),("Liwanag Esperma 20pc #03",81.00),
 ("Manila Wax Votive 6pc #03",59.41),("Manila Wax Votive 6pc #02",71.09),("Export Vigil 12pc #01",60.50),("Manila Wax Votive 6pc #01",82.76),
 ("Export Vigil 6pc #2x6",85.00),("Liwanag Esperma 2pc #24",220.00),("Export Vigil 4pc #2x4",54.50),("Liwanag Esperma 4pc #16",57.75),("Liwanag Esperma 4pc #18",94.75)],
"canned_meat":[("Purefoods Luncheon Meat Chinese Style 165g",40.00),("CDO Luncheon Meat Chinese Style 165g",41.00),
 ("555 Meat Loaf 150g",19.50),("CDO Meat Loaf 150g",21.75),("Argentina Meat Loaf 150g",23.75),("Argentina Meat Loaf 170g",25.25),
 ("Bingo Corned Beef 150g",23.00),("Star Corned Beef 150g",34.00),("Youngs Town Corned Beef 150g",34.25),("Argentina Corned Beef 150g",36.75),("Argentina Corned Beef 175g",41.75),
 ("Purefoods Beef Loaf 150g",18.15),("Bingo Beef Loaf 150g",19.50),("555 Beef Loaf 150g",19.50),("CDO Beef Loaf 150g",21.75),
 ("Argentina Beef Loaf 150g",22.00),("Argentina Beef Loaf 170g",25.00),("Purefoods Beef Loaf 200g",24.90)],
"condiments":[("Datu Puti Vinegar 350mL",19.25),("Silver Swan Vinegar 350mL",19.25),("Silver Swan Vinegar Doy 200mL",8.75),
 ("Lorins Patis PET 350mL",27.50),("Silver Swan Patis Special 350mL",26.00),("Datu Puti Patis 350mL",28.50),("Nelicom Patis Special 350mL",32.75),
 ("Lorins Patis Pouch 150mL",13.25),("Lorins Patis Budget Pouch 350mL",23.75),("Datu Puti Soy Sauce 350mL",21.25),("Silver Swan Soy Sauce 350mL",22.25),
 ("Silver Swan Soy Sauce Doy 200mL",12.00)],
"soap":[("Green Cross Pure Care 55g",15.00),("Safeguard Pure White 55g",22.00),("Green Cross Pure Care 85g",25.75),("Safeguard Pure White 82g",31.25),
 ("Green Cross Pure Care 125g",37.25),("Safeguard Pure White 119g",49.00),("Palmolive Naturals 55g",17.00)],
"batteries":[("Energizer Max AA Pack of 4",216.75),("Eveready Super Heavy Duty D Pack of 2",81.75)],
}
rows=[(c,n,s) for c,l in D.items() for n,s in l]
assert len(rows)==150, len(rows)
assert len({n for _,n,_ in rows})==150
def r(x): return int(x+0.5)
items=[(c,n,s,r(s),r(r(s)*MARKUP[c])) for c,n,s in rows]
# category round-robin with seeded shuffle so any prefix (n=10,30,100) is a mixed sample
rng=random.Random(215); buckets={c:[i for i in items if i[0]==c] for c in D}
for b in buckets.values(): rng.shuffle(b)
order=[]; cats=list(D)
while any(buckets.values()):
    for c in cats:
        if buckets[c]: order.append(buckets[c].pop())
with open("items.csv","w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["name","wholesale_cost","tingi_profit"])
    for c,n,s,cost,pr in order: w.writerow([n,cost,pr])
with open("items_sources.csv","w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["name","category","dti_srp_php","wholesale_cost","markup_assumed","tingi_profit"])
    for c,n,s,cost,pr in order: w.writerow([n,c,s,cost,MARKUP[c],pr])
print(len(order),"items written")
