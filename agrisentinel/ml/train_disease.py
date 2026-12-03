"""Transfer-learning skeleton for maize leaf-condition classification (PyTorch).
NOT RUN in the build environment (no torch, no dataset, no GPU). Treat as a
tested-by-you starting point. Key rules baked in:
 * split BY FARM/ORIGINAL PLANT before augmentation (avoid leakage)
 * report per-class recall + calibration, not accuracy alone
 * validate on FIELD photos, not only lab-background images
Dataset licences must be verified individually before use/redistribution."""
import argparse
import torch
from torch import nn
from torch.utils.data import DataLoader
from torchvision import datasets, models, transforms


def main(root: str, epochs: int = 5, lr: float = 1e-3, batch: int = 32):
    mean, std = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(224, scale=(0.6, 1.0)), transforms.RandomHorizontalFlip(),
        transforms.ColorJitter(0.3, 0.3, 0.2), transforms.ToTensor(), transforms.Normalize(mean, std)])
    eval_tf = transforms.Compose([transforms.Resize(256), transforms.CenterCrop(224),
                                  transforms.ToTensor(), transforms.Normalize(mean, std)])
    train = datasets.ImageFolder(f"{root}/train", train_tf)
    val = datasets.ImageFolder(f"{root}/val", eval_tf)
    model = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.DEFAULT)
    for p in model.features.parameters():
        p.requires_grad = False                       # stage 1: train head only
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, len(train.classes))
    opt = torch.optim.AdamW(model.classifier.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss()
    tl, vl = DataLoader(train, batch, shuffle=True), DataLoader(val, batch)
    for ep in range(epochs):
        model.train()
        for x, y in tl:
            opt.zero_grad(); loss_fn(model(x), y).backward(); opt.step()
        model.eval(); correct = n = 0
        with torch.no_grad():
            for x, y in vl:
                correct += (model(x).argmax(1) == y).sum().item(); n += len(y)
        print(f"epoch {ep+1}: val acc {correct/n:.3f}  (accuracy alone is NOT enough)")
    torch.save({"state": model.state_dict(), "classes": train.classes}, "maize_model.pt")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("root"); ap.add_argument("--epochs", type=int, default=5)
    a = ap.parse_args(); main(a.root, a.epochs)
