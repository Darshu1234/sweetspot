import duckdb
import torch
import numpy as np
from torch import nn

data = duckdb.sql(""" 
    SELECT driven_miles, minutes, price,
    CAST(from_borough = 'Manhattan' AS INTEGER) AS manhattan,
    day(pickup) AS day
    FROM 'data/uber_trips.parquet'
    WHERE from_borough in ('Brooklyn', 'Manhattan')
""").fetchnumpy()


X = np.column_stack([data["driven_miles"], data["minutes"], data["manhattan"]])
y = data["price"]
train = data["day"] <= 24
test = data["day"] > 24

X = (X - X[train].mean(axis=0)) / X[train].std(axis=0) # Z-scores

X = torch.tensor(X, dtype=torch.float32)
y = torch.tensor(y, dtype=torch.float32).reshape(-1,1)
X_train, y_train = X[train], y[train]
X_test, y_test = X[test], y[test]

torch.manual_seed(0)
net = nn.Sequential(nn.Linear(3,16), nn.ReLU(), nn.Linear(16,1))
optimizer = torch.optim.Adam(net.parameters(), lr=0.01)

for step in range(3000):
    rows = torch.randint(len(X_train), (1000,))
    error = net(X_train[rows]) - y_train[rows]
    loss = (error ** 2).mean()

    optimizer.zero_grad()
    loss.backward()
    optimizer.step()

    if step % 500 == 0:
        print(step, "error =", round(loss.item()**0.5,2))

with torch.no_grad():
    test_error = ((net(X_test) - y_test) ** 2).mean().sqrt().item()
print("test error:", round(test_error,2))