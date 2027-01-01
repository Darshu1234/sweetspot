# sweetspot

Living in NYC, I've noticed Ubers are super expensive, but if I ride the subway for a bit first, the same trip can get a lot cheaper. I wanted to optimize that, so I'm building a tool that figures out where to get off the train and call the car.

**Example:** around midday on a weekday, an Uber from W 4 St to JFK costs about $152. From Euclid Av, 10 stops down the A, it's about $32 plus the subway fare. (Estimates from past trips, not live quotes.)

## How it works

1. **Predict Uber prices.** I'm building a model on about 15 million real NYC trips, using stats and ML I'm learning in school and on my own. I'm coding it by hand so I actually understand what's going on under the hood.
2. **Find the best spot to switch.** Next, I'll apply graph theory to the subway map to find where to get off the train for your budget.

## Where it's at

The first pricing model is working. It's a linear regression solved with the normal equation, for trips starting in Brooklyn or Manhattan. It uses miles, minutes, whether the trip starts in Manhattan, and a separate price per minute for Manhattan.

- Trained on October 1-24, 2026 and tested on October 25-31, which it never saw.
- Typical error (RMSE) on the test week: **$15.33**.
- For the same distance, an extra minute adds about $0.69 to a trip starting in Brooklyn and $1.00 to one starting in Manhattan.

It uses each ride's actual miles and minutes, which you only know afterward. The finished tool will need estimates instead.

**Next:** a neural net that has to beat $15.33, then a map of what an Uber to your destination costs from each neighborhood, then the subway routing.

## Run it

On Windows, with Python 3:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python uber_trips.py
.venv\Scripts\python fit.py
```

`uber_trips.py` downloads about 550 MB of trip records and builds the table that `fit.py` learns from.

## What's here

- `fit.py`: the pricing model
- `look.py`: a small script for exploring the data
- `uber_trips.py`, `uber_prices.py`, `gtfs.py`: download and clean the data
- `subway_half/`: an earlier version of the subway routing, which I plan to rewrite
- `archive/`: older experiments

## Data

- Trips: [NYC Taxi & Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), October 2026, Uber only. It gives neighborhoods, not addresses.
- Rain: [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/), Central Park station
- Subway: MTA schedule data
