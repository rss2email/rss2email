# Copyright (C) 2012-2022 Amir Yalon <git@please.nospammail.net>
#                         Dennis Keitzel <github@pinshot.net>
#                         Karthikeyan Singaravelan <tir.karthi@gmail.com>
#                         Léo Gaspard <leo@gaspard.io>
#                         Profpatsch <mail@profpatsch.de>
#                         W. Trevor King <wking@tremily.us>
#                         auouymous <au@qzx.com>
#
# This file is part of rss2email.
#
# rss2email is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free Software
# Foundation, either version 2 of the License, or (at your option) version 3 of
# the License.
#
# rss2email is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR
# A PARTICULAR PURPOSE.  See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along with
# rss2email.  If not, see <http://www.gnu.org/licenses/>.

"""Odds and ends
"""

import importlib as _importlib
import re as _re
import sys as _sys
import threading as _threading
import xml.sax.saxutils as _saxutils

from . import error as _error


class TimeLimitedFunction (_threading.Thread):
    """Run `function` with a time limit of `timeout` seconds.

    >>> import time
    >>> def sleeping_return(sleep, x):
    ...     time.sleep(sleep)
    ...     return x
    >>> TimeLimitedFunction('sleeping', 0.5, sleeping_return)(0.1, 'x')
    'x'
    >>> TimeLimitedFunction('sleeping', 0.5, sleeping_return)(10, 'y')
    Traceback (most recent call last):
      ...
    rss2email.error.TimeoutError: 0.5 second timeout exceeded in sleeping
    >>> TimeLimitedFunction('sleep', 0.5, time.sleep)('x') # doctest: +ELLIPSIS
    Traceback (most recent call last):
      ...
    rss2email.error.TimeoutError: error while running time limited function in sleep: ...
    """
    def __init__(self, name, timeout, target, **kwargs):
        super(TimeLimitedFunction, self).__init__(target=target, daemon=True, **kwargs)
        self.name = name
        self.timeout = timeout
        self.result = None
        self.error = None

    def run(self):
        """Based on Thread.run().

        We add handling for self.result and self.error.
        """
        try:
            if self._target:
                self.result = self._target(*self._args, **self._kwargs)
        except:
            self.error = _sys.exc_info()
        finally:
            # Avoid a refcycle if the thread is running a function with
            # an argument that has a member that points to the thread.
            del self._target, self._args, self._kwargs

    def __call__(self, *args, **kwargs):
        self._args = args
        self._kwargs = kwargs
        self.start()
        self.join(self.timeout)
        if self.error:
            raise _error.TimeoutError(
                time_limited_function=self) from self.error[1]
        elif self.is_alive():
            raise _error.TimeoutError(time_limited_function=self)
        return self.result


def single_line(string):
    r"""Replace line breaks with spaces, so `string` is safe in a header

    >>> single_line('no line breaks')
    'no line breaks'
    >>> single_line('one\r\ntwo\rthree\nfour')
    'one two three four'
    """
    return ' '.join(string.splitlines())


# URLs with these schemes can run scripts when opened
_UNSAFE_URL_REGEXP = _re.compile('(javascript|vbscript|data):', _re.IGNORECASE)

def html_url(url):
    r"""Escape a URL for use in a double-quoted HTML attribute

    >>> html_url('http://example.com/?a=1&b=2')
    'http://example.com/?a=1&amp;b=2'
    >>> html_url('http://example.com/" onclick="alert(1)')
    'http://example.com/&quot; onclick=&quot;alert(1)'

    Return an empty string for URLs that can run scripts.  Browsers
    ignore some whitespace and control characters, so we do too:

    >>> html_url('javascript:alert(1)')
    ''
    >>> html_url(' Java\nScript:alert(1)')
    ''
    """
    if _UNSAFE_URL_REGEXP.match(_re.sub(r'[\x00-\x20]', '', url)):
        return ''
    return _saxutils.escape(url, {'"': '&quot;'})


def import_name(obj):
    """Return the full import name for a Python object

    Note that this does not always exist (e.g. for dynamically
    generated functions). A working example:

    >>> import_name(import_name)
    'rss2email.util import_name'

    Note the space between the module (``rss2email.util``) and the
    function within the module (``import_name``).
    """
    name = "{} {}".format(obj.__module__, obj.__qualname__)
    if import_function(name) is obj:
        return name
    else:
        raise ValueError(obj)

def import_function(name):
    """Import a function using the full import name

    >>> import_function('rss2email.util import_function')  # doctest: +ELLIPSIS
    <function import_function at 0x...>
    >>> import_function(import_name(import_function))  # doctest: +ELLIPSIS
    <function import_function at 0x...>

    >>> import_function('rss2email.util does_not_exist')
    Traceback (most recent call last):
      ...
    AttributeError: module 'rss2email.util' has no attribute 'does_not_exist'
    >>> import_function('rss2email.util has invalid syntax')
    Traceback (most recent call last):
      ...
    AttributeError: module 'rss2email.util' has no attribute 'has invalid syntax'
    >>> import_function('rss2email.util.no_space')
    Traceback (most recent call last):
      ...
    ValueError: rss2email.util.no_space
    """
    try:
        module_name,function_name = name.split(' ', 1)
    except ValueError as e:
        raise ValueError(name) from e
    module = _importlib.import_module(module_name)
    return getattr(module, function_name)
