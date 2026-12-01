#!/usr/bin/env python3
# Runs on Sol/Phoenix system Python 3.6: keep this file 3.6-compatible.

import os
import re
import pwd
import getpass
from datetime import datetime
import subprocess
import textwrap
import argparse
import sys
import json

# Name and version become path components: <output_dir>/<name>/<version>.lua
SAFE_COMPONENT = re.compile(r'^[A-Za-z0-9_+][A-Za-z0-9._+-]*$')


def format_text(text):
    wrapper = textwrap.TextWrapper(
        width=78,
        expand_tabs=True,
        break_long_words=False,
        break_on_hyphens=False
    )
    wrapped_lines = wrapper.wrap(text)
    indented_text = '\n'.join('  ' + line for line in wrapped_lines)
    return indented_text


class ModuleInfo:
    def __init__(self):
        self.name = ""
        self.version = ""
        self.desc = ""
        self.description = ""
        self.url = ""
        self.asurite = ""
        self.admin = ""
        self.date = datetime.today().strftime('%Y-%m-%d')


def validate_component(label, value):
    """Exit with an error unless value is safe to use as a path component."""
    if not SAFE_COMPONENT.match(value) or '..' in value:
        print(
            "Error: invalid {} '{}'. Use letters, digits, '.', '_', '+', '-' "
            "(no '/', '..', spaces, or leading '.' or '-').".format(label, value),
            file=sys.stderr,
        )
        sys.exit(1)


def env_name(name):
    """Turn a module name into an environment variable prefix: py-foo -> PY_FOO."""
    result = re.sub(r'[^A-Za-z0-9]', '_', name).upper()
    if result[:1].isdigit():
        result = '_' + result
    return result


def parse_gecos(gecos, fallback):
    """Extract a full name from a GECOS field.

    Handles the ASU form '[ First Last - University Staff - ... ]' and the
    classic 'First Last,room,phone,...' form. Returns fallback if empty.
    """
    text = gecos.strip()
    if text.startswith('['):
        text = text[1:]
    if text.endswith(']'):
        text = text[:-1]
    text = text.split(',')[0]
    text = text.split(' - ')[0]
    text = ' '.join(text.split())
    return text or fallback


def get_user_details(username=None, privileged_users=None):
    """Return (username, full_name) for the module author."""
    if privileged_users is None:
        privileged_users = ['root', 'software']

    if username:
        asurite = username
    else:
        try:
            asurite = os.getlogin()
        except Exception:
            asurite = getpass.getuser()

    if asurite in privileged_users:
        asurite = input("Running as '{}'. Please enter your personal username: ".format(asurite)).strip()
        if not asurite:
            print("Error: Username cannot be empty.", file=sys.stderr)
            sys.exit(1)

    try:
        user_info = pwd.getpwnam(asurite)
    except KeyError:
        print("Error: User '{}' not found.".format(asurite), file=sys.stderr)
        sys.exit(1)

    return asurite, parse_gecos(user_info.pw_gecos, asurite)


def replace_templates(template, info, domain):
    replacements = {
        '{{name}}': info.name,
        '{{version}}': info.version,
        '{{description}}': info.description,
        '{{url}}': info.url,
        '{{admin}}': info.admin,
        '{{email}}': "{}@{}".format(info.asurite, domain),
        # Bare username. Older templates wrote '{{asurite}}@asu.edu' themselves.
        '{{asurite}}': info.asurite,
        '{{env_name}}': env_name(info.name),
        '{{date}}': info.date
    }

    for placeholder, value in replacements.items():
        template = template.replace(placeholder, value)

    return template


def main():
    # --- Configuration File Handling ---
    script_dir = os.path.dirname(os.path.realpath(__file__))
    config_file_path = os.path.join(script_dir, 'config.json')

    settings = {}
    try:
        with open(config_file_path, 'r') as config_file:
            config = json.load(config_file)
            settings = config.get('Settings', {})
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    default_output_dir = settings.get('output_dir', '/packages/modulefiles/apps')
    default_domain = settings.get('domain', 'asu.edu')
    default_template = settings.get('module_template', 'module.tmpl')
    default_editor = settings.get('editor', 'vim')
    privileged_users = settings.get('privileged_users', ['root', 'software'])

    # --- Argument Parsing ---
    parser = argparse.ArgumentParser(
        description="Create a Lua module file for a manually installed application.",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument('-n', '--name', help="The name of the module.")
    parser.add_argument('-v', '--version', help="The version of the module.")
    parser.add_argument('-d', '--desc', help="A short, one-line description of the module.")
    parser.add_argument('-u', '--url', help="A URL for the software's homepage.")
    parser.add_argument('-a', '--asurite', help="The username of the module creator.")
    parser.add_argument(
        '--author',
        help="Full name for the BLAME line. (Default: taken from the user's GECOS field)"
    )
    parser.add_argument(
        '-o', '--output-dir',
        default=default_output_dir,
        help="The base directory to write the module file to. (Default: {})".format(default_output_dir)
    )
    parser.add_argument(
        '--domain',
        default=default_domain,
        help="The email domain for the module creator. (Default: {})".format(default_domain)
    )
    parser.add_argument(
        '-f', '--force',
        action='store_true',
        help="Overwrite the module file if it already exists."
    )
    parser.add_argument(
        '-e', '--edit',
        action='store_true',
        help="Immediately open the new module file in '{}' after creation.".format(default_editor)
    )
    args = parser.parse_args()

    module_info = ModuleInfo()

    # Populate from args or interactive input
    module_info.name = (args.name or input("Enter module name: ")).strip()
    module_info.version = (args.version or input("Enter module version: ")).strip()
    module_info.desc = (args.desc or input("Enter module description: ")).strip()
    module_info.url = (args.url or input("Enter module URL: ")).strip()

    if not all([module_info.name, module_info.version, module_info.desc]):
        print("Error: Name, version, and description are required.", file=sys.stderr)
        sys.exit(1)

    validate_component('name', module_info.name)
    validate_component('version', module_info.version)

    dir_path = os.path.join(args.output_dir, module_info.name)
    output_filename = os.path.join(dir_path, "{}.lua".format(module_info.version))
    if os.path.exists(output_filename) and not args.force:
        print("Error: '{}' already exists. Use --force to overwrite it.".format(output_filename),
              file=sys.stderr)
        sys.exit(1)

    module_info.description = format_text(module_info.desc)
    module_info.asurite, module_info.admin = get_user_details(args.asurite, privileged_users)
    if args.author:
        module_info.admin = args.author.strip()

    # Read the template file
    if os.path.isabs(default_template):
        file_path = default_template
    else:
        file_path = os.path.join(script_dir, default_template)
    try:
        with open(file_path, "r") as template_file:
            template = template_file.read()
    except FileNotFoundError:
        print("Error: Template file not found at '{}'".format(file_path), file=sys.stderr)
        sys.exit(1)

    # Replace templates
    output = replace_templates(template, module_info, args.domain)

    # Create the directory
    try:
        os.makedirs(dir_path, exist_ok=True)
    except OSError as e:
        print("Error: Could not create directory '{}': {}".format(dir_path, e), file=sys.stderr)
        sys.exit(1)

    # Create the output file
    try:
        with open(output_filename, "w") as output_file:
            output_file.write(output)
    except IOError as e:
        print("Error: Could not write to file '{}': {}".format(output_filename, e), file=sys.stderr)
        sys.exit(1)

    if args.edit:
        subprocess.run([default_editor, output_filename])
    else:
        print("Module file created successfully: {}".format(output_filename))
        answer = input("Do you want to edit the module file with {} now? (y/n) ".format(default_editor)).lower().strip()
        if answer == 'y':
            subprocess.run([default_editor, output_filename])


if __name__ == "__main__":
    main()
