# COPR SCM build entry point ("make srpm" build method).
#
# COPR invokes:
#   make -f .copr/Makefile srpm outdir="<outdir>" spec="<spec_path>"
# inside a mock chroot, then rebuilds the produced SRPM for every chroot
# enabled in the COPR project.
#
# The source tarball is generated from the checkout COPR just cloned, so it
# always matches the version and spec of the commit being built.

NAME    := kanaquiz
ROOT    := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
SPEC    := $(ROOT)/packaging/$(NAME).spec
VERSION := $(shell sed -n 's/^Version:[[:space:]]*//p' "$(SPEC)" | head -n1)
SRCDIR  := $(ROOT)/.copr/sources

srpm:
	dnf -y install --setopt=install_weak_deps=False rpm-build pyproject-rpm-macros
	mkdir -p "$(outdir)" "$(SRCDIR)"
	tar -C "$(ROOT)" \
		--exclude-vcs --exclude='__pycache__' --exclude='*.pyc' \
		--exclude='*.egg-info' --exclude='./build' --exclude='./dist' \
		--exclude='./.copr/sources' \
		--transform='s,^\./,$(NAME)-$(VERSION)/,' \
		-czf "$(SRCDIR)/$(NAME)-$(VERSION).tar.gz" .
	rpmbuild -bs "$(SPEC)" \
		--define "_sourcedir $(SRCDIR)" \
		--define "_srcrpmdir $$(realpath "$(outdir)")"

.PHONY: srpm
