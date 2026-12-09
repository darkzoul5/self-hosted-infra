from pathlib import Path
import re
import yaml


README = Path("README.md")

COMPOSE_PATTERNS = [
    "compose.yml",
    "compose.yaml",
    "docker-compose.yml",
    "docker-compose.yaml",
]

START_MARKER = "<!-- compose-stats-start -->"
END_MARKER = "<!-- compose-stats-end -->"


MUTABLE_TAGS = {
    "latest",
    "stable",
    "main",
    "master",
    "edge",
    "dev",
    "nightly",
}


def find_compose_files():
    files = []

    for pattern in COMPOSE_PATTERNS:
        files.extend(Path(".").rglob(pattern))

    return sorted(set(files))


def is_pinned(image):
    if "@" in image:
        return True

    image_name = image.split("/")[-1]

    if ":" not in image_name:
        return False

    tag = image_name.rsplit(":", 1)[1]

    return tag not in MUTABLE_TAGS


def extract_stats(compose_files):
    images = set()
    mutable_images = set()

    stacks = len(compose_files)
    services = 0
    networks = set()

    for compose_file in compose_files:
        try:
            with compose_file.open() as file:
                data = yaml.safe_load(file) or {}

        except yaml.YAMLError as exc:
            raise ValueError(f"Failed parsing {compose_file}: {exc}") from exc

        services_data = data.get("services", {})

        services += len(services_data)

        for service in services_data.values():
            image = service.get("image")

            if image:
                images.add(image)

                if not is_pinned(image):
                    mutable_images.add(image)

        compose_networks = data.get("networks", {})

        for network in compose_networks:
            networks.add(network)

    pinned_count = len(images) - len(mutable_images)

    return {
        "stacks": stacks,
        "services": services,
        "images": images,
        "mutable_tags": len(mutable_images),
        "pinned_images": pinned_count,
        "networks": len(networks),
    }


def generate_markdown(stats):

    badges = f"""
![Stacks](https://img.shields.io/badge/stacks-{stats['stacks']}-blue)
![Services](https://img.shields.io/badge/services-{stats['services']}-blue)
![Images](https://img.shields.io/badge/images-{len(stats['images'])}-green)
![Networks](https://img.shields.io/badge/networks-{stats['networks']}-purple)
"""

    output = f"""
## Infrastructure at a Glance

Statistics are generated from the Compose files included in this repository. Some services and configuration details have been omitted for privacy and security.

{badges}

| Metric | Count |
|-|-:|
| Compose stacks | {stats['stacks']} |
| Services | {stats['services']} |
| Unique images | {len(stats['images'])} |
| Networks | {stats['networks']} |
"""

    output += f"""
### Image Pinning (Tag-Based Estimate)

| Type | Count |
|-|-:|
| Pinned images | {stats['pinned_images']} |
| Mutable-tag images | {stats['mutable_tags']} |

"""
    output += END_MARKER

    return START_MARKER + output.split(START_MARKER)[-1]


def update_readme(content):

    if not README.exists():
        README.write_text(content, encoding="utf-8")
        return

    current = README.read_text(encoding="utf-8")

    pattern = (
        re.escape(START_MARKER)
        + ".*?"
        + re.escape(END_MARKER)
    )

    if re.search(pattern, current, re.DOTALL):
        current = re.sub(
            pattern,
            content,
            current,
            flags=re.DOTALL,
        )
    else:
        current += "\n\n" + content

    README.write_text(current, encoding="utf-8")


def main():
    compose_files = find_compose_files()

    if not compose_files:
        print("No compose files found")
        return

    stats = extract_stats(compose_files)

    markdown = generate_markdown(stats)

    update_readme(markdown)

    print(
        f"Updated README: "
        f"{stats['stacks']} stacks, "
        f"{len(stats['images'])} images"
    )


if __name__ == "__main__":
    main()