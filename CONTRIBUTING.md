# Contributing Guidelines

Thank you for your interest in contributing to this project! We welcome contributions of all kinds, including bug reports, feature requests, documentation improvements, and code changes.

## Reporting Issues and Requesting Features

Before creating a new issue, please check the existing issues to see if someone has already reported it or requested the feature.

When submitting an issue, please:
- Use the provided issue templates if available.
- Provide clear and detailed information to help us understand the problem or feature request.
- Include steps to reproduce for bugs, along with environment details (OS, Python version, etc.).

## Project Setup

To get started with local development, follow these steps:

1. **Fork the repository** on GitHub.
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/YOUR-USERNAME/Export-Automation.git
   cd Export-Automation
   ```
3. **Set up a virtual environment** (recommended):
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```
4. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt # if available
   ```

## Development Workflow

1. **Create a branch** for your feature or bug fix:
   ```bash
   git checkout -b feature/your-feature-name
   ```
2. **Make your changes** locally. Keep your commits atomic and well-documented.
3. **Run tests and formatting checks** to ensure your code meets our quality standards. We recommend using `pytest` for tests and `black`/`flake8` for formatting and linting.
4. **Commit your changes**. Use clear and descriptive commit messages.
   ```bash
   git commit -m "feat: Add new feature"
   ```
5. **Push your branch** to your fork:
   ```bash
   git push origin feature/your-feature-name
   ```
6. **Open a Pull Request (PR)** against the `main` branch of this repository.

## Guidelines for Pull Requests

- Use the provided PR template.
- Ensure all tests and CI checks pass.
- Link the PR to any related issues.
- Provide a clear summary of the changes and how they were tested.

## Code Style and Testing

- Follow PEP 8 guidelines for Python code.
- Ensure your code is formatted properly (e.g., using `black`).
- Write unit tests for new functionality or bug fixes.
- Run the full test suite before submitting a PR.
