# -*- coding: utf-8 -*-
from __future__ import print_function

import pickle


PKL_PATH = r"data\kuka_kr10_r1100_2\model\kuka_kr10_r1100_2.pkl"


def main():
    with open(PKL_PATH, "rb") as f:
        model = pickle.load(f)

    print("PKL:", PKL_PATH)
    print("")

    print("Attributes:")
    for name in sorted(model.__dict__.keys()):
        print("  " + name)

    print("")
    print("dof =", model.dof)
    print("base_num =", model.base_num)
    print("use_Ia =", model.use_Ia)
    print("bary_param_count =", len(model.bary_param))
    print("std_param_count =", len(model.std_param))

    print("")
    print("Base parameters:")
    for i, param in enumerate(model.base_param):
        print("[%02d] %s" % (i + 1, param))

    print("")
    print("Bary parameters:")
    for i, param in enumerate(model.bary_param):
        print("[%02d] %s" % (i + 1, param))


if __name__ == "__main__":
    main()
