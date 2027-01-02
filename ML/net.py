import duckdb
import torch
import numpy as np
from torch import nn

data = duckdb.sql(""" 
    SELECT driven_miles, minutes, price,
    from_zone, to_zone,
    day(pickup) AS day,
    hour(pickup) AS hour,
    FROM 'data/uber_trips.parquet'
    WHERE from_borough in ('Brooklyn', 'Manhattan')
""").fetchnumpy()


X = np.column_stack([data["driven_miles"], data["minutes"]])
y = data["price"]
train = data["day"] <= 24
test = data["day"] > 24
X = (X - X[train].mean(axis=0)) / X[train].std(axis=0) # Z-scores

X = torch.tensor(X, dtype=torch.float32)
y = torch.tensor(y, dtype=torch.float32).reshape(-1,1)
start = torch.tensor(data["from_zone"],dtype=torch.long)
end = torch.tensor(data["to_zone"],dtype=torch.long)
hour = torch.tensor(data["hour"],dtype=torch.long)
X_train, y_train = X[train], y[train]
X_test, y_test = X[test], y[test]

torch.manual_seed(0)

start_table = nn.Embedding(266,4)
end_table = nn.Embedding(266,4)
hour_table = nn.Embedding(24,4)
net = nn.Sequential(nn.Linear(14,16), nn.ReLU(), nn.Linear(16,1))

def predict(X,start,end,hour):
    return net(torch.cat([X,start_table(start), end_table(end),hour_table(hour)], dim=1))
# predict looks up both neighborhoods, 
# then torch.cat glues their numbers onto miles and minutes, 
# side by side, like column_stack
weights = [*net.parameters(), *start_table.parameters(), *end_table.parameters(), *hour_table.parameters()]
optimizer = torch.optim.Adam(weights, lr=0.01)

start_train, end_train, hour_train = start[train], end[train], hour[train]

for step in range(3000):
    rows = torch.randint(len(X_train), (1000,))
    error = predict(X_train[rows], start_train[rows], end_train[rows],hour_train[rows]) - y_train[rows]
    loss = (error ** 2).mean()

    optimizer.zero_grad()
    loss.backward()
    optimizer.step()

    if step % 500 == 0:
        print(step, "error =", round(loss.item()**0.5,2))

with torch.no_grad():
    test_error = ((predict(X_test, start[test], end[test],hour[test]) - y_test) ** 2).mean().sqrt().item()
print("test error:", round(test_error,2))