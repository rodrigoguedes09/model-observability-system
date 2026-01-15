# Contributing to ML Observability System

Thank you for your interest in contributing to the ML Observability System! This document provides guidelines and instructions for contributing.

## Development Setup

### Prerequisites

- Python 3.11+
- PostgreSQL 15+
- Redis 7+
- Docker & Docker Compose (optional)

### Local Development

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/model-observability-system.git
   cd model-observability-system
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Setup environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

5. **Run database migrations**
   ```bash
   alembic upgrade head
   ```

6. **Start services**
   ```bash
   # Option 1: Docker Compose
   docker-compose up -d

   # Option 2: Local services
   # Start PostgreSQL and Redis manually
   uvicorn app.main:app --reload
   ```

## Code Style

We follow PEP 8 with some modifications:

- Line length: 88 characters (Black default)
- Use type hints where appropriate
- Write docstrings for all public functions and classes
- Use Google-style docstrings

### Formatting

Format your code before committing:

```bash
# Format code
black app/ tests/

# Check linting
ruff check app/

# Type checking
mypy app/
```

Or use the Makefile:

```bash
make format
make lint
```

## Testing

### Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/unit/test_drift_detection.py -v

# Use Makefile
make test
```

### Writing Tests

- Write unit tests for all new functionality
- Aim for >80% code coverage
- Use pytest fixtures for common setup
- Mock external dependencies (database, Redis, HTTP calls)

Example:

```python
import pytest
from unittest.mock import Mock

def test_drift_detection():
    """Test drift detection with known data."""
    detector = DriftDetector()
    result = detector.detect(baseline=[1, 2, 3], current=[4, 5, 6])
    assert result.is_drifted == True
```

## Pull Request Process

1. **Create a branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes**
   - Write clean, documented code
   - Add tests for new functionality
   - Update documentation as needed

3. **Run checks locally**
   ```bash
   make check  # Runs lint + tests
   ```

4. **Commit your changes**
   ```bash
   git add .
   git commit -m "Add feature: description"
   ```

   Commit message format:
   - `feat:` New feature
   - `fix:` Bug fix
   - `docs:` Documentation changes
   - `test:` Test additions/changes
   - `refactor:` Code refactoring
   - `perf:` Performance improvements

5. **Push and create PR**
   ```bash
   git push origin feature/your-feature-name
   ```

   Then create a Pull Request on GitHub with:
   - Clear description of changes
   - Link to related issues
   - Screenshots (if UI changes)
   - Test results

## Code Review Guidelines

### For Contributors

- Respond to feedback promptly
- Be open to suggestions
- Ask questions if feedback is unclear

### For Reviewers

- Be respectful and constructive
- Focus on code quality and design
- Suggest improvements with examples
- Approve when standards are met

## Architecture Guidelines

### Adding New Features

When adding new features:

1. **Follow existing patterns**
   - Use FastAPI dependency injection
   - Implement services in `app/services/`
   - Define schemas in `app/models/schemas.py`

2. **Database changes**
   - Create Alembic migration
   - Add indexes for query optimization
   - Document schema changes

3. **API endpoints**
   - Follow RESTful conventions
   - Add request/response schemas
   - Include error handling
   - Write OpenAPI documentation

4. **Caching strategy**
   - Cache expensive computations
   - Set appropriate TTLs
   - Invalidate cache on updates

### Performance Considerations

- Optimize database queries (use indexes)
- Implement pagination for large result sets
- Use async operations where appropriate
- Profile code for bottlenecks

## Documentation

### Code Documentation

- Write docstrings for all public APIs
- Include parameter types and return values
- Add usage examples for complex functions

Example:

```python
def calculate_psi(baseline: List[float], current: List[float]) -> float:
    """
    Calculate Population Stability Index (PSI).
    
    Args:
        baseline: Baseline data samples
        current: Current data samples
        
    Returns:
        PSI value indicating distribution shift
        
    Example:
        >>> baseline = [1, 2, 3, 4, 5]
        >>> current = [2, 3, 4, 5, 6]
        >>> psi = calculate_psi(baseline, current)
        >>> print(f"PSI: {psi:.4f}")
    """
```

### README Updates

Update README.md when:
- Adding new features
- Changing configuration
- Modifying deployment process
- Adding dependencies

## Release Process

1. Update version in `app/__init__.py`
2. Update CHANGELOG.md
3. Create git tag: `git tag -a v1.x.x -m "Release v1.x.x"`
4. Push tag: `git push origin v1.x.x`

## Questions?

- Open an issue for bugs or feature requests
- Start a discussion for questions
- Contact maintainers for urgent matters

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
