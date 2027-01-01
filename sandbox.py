import torch
from torch import nn
"""
trip = torch.tensor([[1.05, 8.23, 0.0]])   # miles, minutes, manhattan

layer1 = nn.Linear(3, 2) # (#inputs, #neurons)
bend = nn.ReLU()
layer2 = nn.Linear(2, 1)

a = layer1(trip)
b = bend(a)
c = layer2(b)

print("after layer1:", a)
print("after bend:  ", b)
print("after layer2:", c)
net = nn.Sequential(layer1, bend, layer2)
print("all at once: ", net(trip))

optimizer = torch.optim.Adam(net.parameters(), lr=0.01)
# net.parameters() is the list of every w and b in the net
# lr = learning rate -> step_size
# torch.optim is torchs box of optimizer and Adam is the one we picked
# this line does nothing yet, but whne the loop calls optimizer.step() that line replaces
# w = w - step_size * slope_w
# b = b - step_size * slope_b
"""
zones = nn.Embedding(266,4)
ids = torch.tensor([13,249,13])
print(zones(ids))

