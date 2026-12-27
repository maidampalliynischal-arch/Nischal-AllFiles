import ollama
import fasterwisper

tasks = []

def menu():
    print("To-Do List Menu:")
    print("1. Add Task")
    print("2. View Tasks")
    print("3. Mark Task as Completed")
    print("4. Remove Task")
    print("5. Exit")

def add_task():
    task = input("enter a task: ")
    tasks.append({"task": task, "done": False})

def view_task():
    if not tasks:
        print("No tasks in the list.")
    else:
        print("Tasks:")
        for i, task in enumerate(tasks, start=1):
            status = "✓" if task["done"] else "✗"
            print(f"{i}. [{status}] {task['task']}")

def mark_task_completed():
    view_task()
    if not tasks:
        return
    try:
        index = int(input(("Enter the task no. to mark done: "))) - 1 
        if(0 <= index < len(tasks)):
            tasks[index]["done"] = True
            print(f"task {index+1} marked done.")
        else:
            print("Invalid task number.")
    except ValueError:
        print("Please enter a valid number.")


def remove_task():
    view_task()
    if not tasks:
        return
    try:
        index = int(input("Enter the task no. to remove: ")) - 1
        if(0 <= index < len(tasks)):
            removed_task = tasks.pop(index)
            print(f"task '{removed_task['task']}' removed.")
        else:
            print("Invalid task number.")
    except ValueError:
        print("Please enter a valid number.")

if __name__ == "__main__":
    while True:
        menu()
        choice = input("Enter your choice (1-5): ")
        if choice == "1":
            add_task()
        elif choice == "2":
            view_task()
        elif choice == "3":
            mark_task_completed()
        elif choice == "4":
            remove_task()
        elif choice == "5":
            print("Exiting the program.")
            break
        else:
            print("Invalid choice. Please try again.")