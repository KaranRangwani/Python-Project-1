import csv
import os
from datetime import datetime

FILE = "tasks.csv"
FIELDS = ["subject", "name", "deadline", "hours", "difficulty"]


def add_task():
    subject = input("Subject: ").strip()
    name = input("Task name: ").strip()

    while True:
        deadline = input("Deadline (YYYY-MM-DD): ").strip()
        try:
            datetime.strptime(deadline, "%Y-%m-%d")
            break
        except ValueError:
            print("Invalid date. Use YYYY-MM-DD.")

    while True:
        try:
            hours = float(input("Hours needed: "))
            if hours > 0:
                break
            print("Hours must be more than 0.")
        except ValueError:
            print("Please enter a number.")

    while True:
        try:
            difficulty = int(input("Difficulty (1-5): "))
            if 1 <= difficulty <= 5:
                break
            print("Enter a number from 1 to 5.")
        except ValueError:
            print("Please enter a whole number.")

    return {"subject": subject, "name": name, "deadline": deadline,
            "hours": hours, "difficulty": difficulty}


def save_tasks(tasks):
    with open(FILE, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(tasks)


def load_tasks():
    if not os.path.exists(FILE):
        return []
    with open(FILE, newline="") as f:
        tasks = list(csv.DictReader(f))
    for t in tasks:
        t["hours"] = float(t["hours"])
        t["difficulty"] = int(t["difficulty"])
    return tasks
#FORMULA: (difficulty * hours) / days_left

def priority_score(task):
    deadline = datetime.strptime(task["deadline"], "%Y-%m-%d")
    days_left = (deadline - datetime.now()).days
    return (task["difficulty"] * task["hours"]) / max(days_left, 1)


def show_tasks(tasks):
    if not tasks:
        print("No tasks yet.")
        return
    ranked = sorted(tasks, key=priority_score, reverse=True)
    print("\nRank  Score  Subject      Task            Deadline")
    for i, t in enumerate(ranked, start=1):
        print(f"{i:<5} {priority_score(t):<6.2f} {t['subject']:<12} "
              f"{t['name']:<15} {t['deadline']}")


tasks = load_tasks()
tasks.append(add_task())
save_tasks(tasks)
show_tasks(tasks)