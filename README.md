# sweetspot

Living in NYC, I've noticed Ubers are super expensive, but if I ride the subway for a bit first, the same trip can get a lot cheaper. I wanted to optimize that, so I'm building a tool that figures out where to get off the train and call the car.

**Example:** around midday on a weekday, an Uber from W 4 St to JFK costs about $152. From Euclid Av, 10 stops down the A, it's about $32 plus the subway fare. (Estimates from past trips, not live quotes.)

## How it works

1. **Predict Uber prices.** I'm building a model on about 15 million real NYC trips, using stats and ML I'm learning in school and on my own. I'm coding it by hand so I actually understand what's going on under the hood.
2. **Find the best spot to switch.** Next, I'll apply graph theory to the subway map to find where to get off the train for your budget.

## Where it's at

Two pricing models are working, both for trips starting in Brooklyn or Manhattan. They're trained on October 1-24, 2026 and tested on October 25-31, which they never saw.

| Model | Inputs | Typical error (RMSE) on the test week |
|---|---|---|
| Linear regression | miles, minutes, starts in Manhattan, minutes x Manhattan | $15.33 |
| Neural net | miles, minutes, starts in Manhattan | **$15.16** |

**The regression** is solved with the normal equation. It found that, for the same distance, an extra minute adds about $0.69 to a trip starting in Brooklyn and $1.00 to one starting in Manhattan.

**The neural net** has one layer of 16 neurons, built in PyTorch. Before that, I trained a single neuron from scratch with gradient descent (`ML/neuron.py`) to understand how the learning works.

The net only barely wins, because it gets the same facts as the regression. Better inputs should help more than a bigger model.

Both use each ride's actual miles and minutes, which you only know afterward. The finished tool will need estimates instead.

**Next:** teach the net the exact start and end neighborhoods, then make a map of what an Uber to your destination costs from each neighborhood, then the subway routing.

## Run it

On Windows, with Python 3:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uber.uber_trips
.venv\Scripts\python ML/fit.py
.venv\Scripts\python ML/net.py
```

`uber/uber_trips.py` downloads about 550 MB of trip records and builds the table that both models learn from.

## What's here

- `ML/fit.py`: the linear regression
- `ML/net.py`: the neural net
- `ML/neuron.py`: one neuron trained by hand on three trips
- `ML/sandbox.py`: small PyTorch experiments
- `ML/look.py`: a small script for exploring the data
- `uber/`: downloads and cleans the trip data, with its tests
- `gtfs.py`: downloads and reads the subway schedule
- `subway_half/`: an earlier version of the subway routing, which I plan to rewrite
- `archive/`: older experiments

## Data

- Trips: [NYC Taxi & Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), October 2026, Uber only. It gives neighborhoods, not addresses.
- Rain: [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/), Central Park station
- Subway: MTA schedule data
