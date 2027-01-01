import numpy as np

minutes = np.array([8.23,19.38,34.62])
price = np.array([13.35,18.82,34.77])

x = (minutes - minutes.mean()) / minutes.std()

w = 0.0
b = 0.0
step_size = 0.1

for step in range(50):
    guess = w * x + b
    error = guess - price

    slope_w = np.mean(2 * error * x)
    slope_b = np.mean(2 * (w * x + b - price))
    
    w = w - step_size * slope_w
    b = b - step_size * slope_b
    if step % 5 == 0:
        print(step, "w =", round(w, 4), "b =", round(b, 4),
              "error =", round(np.sqrt(np.mean(error ** 2)), 2))
