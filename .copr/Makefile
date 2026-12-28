# COPR SCM build entry point ("make srpm" build method).
#
# COPR invokes:
#   make -f .copr/Makefile srpm outdir="<outdir>" spec="<spec_path>"
# inside a mock chroot, then rebuilds the produced SRPM for every chroot
# enabled in the COPR project.
#
# The spec's Source0 points to the GitHub tag archive of the same version,
# so we fetch exactly that tarball and hand it to rpmbuild -bs.

NAME    := kanaquiz
ROOT    := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
SPEC    := $(ROOT)/packaging/$(NAME).spec
VERSION := $(shell sed -n 's/^Version:[[:space:]]*//p' "$(SPEC)" | head -n1)
TARBALL := $(NAME)-$(VERSION).tar.gz
URL     := https://github.com/IZ0FIU/kanaquiz/archive/refs/tags/v$(VERSION).tar.gz
SRCDIR  := $(ROOT)/.copr/sources

srpm:
	dnf -y install --setopt=install_weak_deps=False rpm-build pyproject-rpm-macros curl
	mkdir -p "$(outdir)" "$(SRCDIR)"
	curl -fsSL -o "$(SRCDIR)/$(TARBALL)" "$(URL)"
	rpmbuild -bs "$(SPEC)" \
		--define "_sourcedir $(SRCDIR)" \
		--define "_srcrpmdir $$(realpath "$(outdir)")"

.PHONY: srpm
