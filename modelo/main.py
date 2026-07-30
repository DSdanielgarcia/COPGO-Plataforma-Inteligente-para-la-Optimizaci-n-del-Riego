import argparse
import subprocess
import sys


def main():

    parser = argparse.ArgumentParser(
        description="Sistema de predicción de humedad y riego"
    )

    parser.add_argument(
        "--mode",
        type=str,
        required=True,
        choices=["train", "predict"],
        help="Modo de ejecución"
    )

    args = parser.parse_args()

    if args.mode == "train":

        print("\n[INFO] Iniciando entrenamiento...\n")

        subprocess.run([sys.executable, "train.py"])

    elif args.mode == "predict":

        print("\n[INFO] Iniciando inferencia...\n")

        subprocess.run([sys.executable, "predict.py"])


if __name__ == "__main__":
    main()