<?xml version="1.0" encoding="UTF-8"?>
<!-- *********************************************************************** -->
<!-- Collection of extended xslt functions usable in XSL-Templates -->
<!-- Usage: The current state loads the translation messages into scope -->
<!-- Author: Harald Hanöfner -->
<!-- *********************************************************************** -->

<xsl:stylesheet version="2.0"
    xmlns:tmo="http://4hy.de/tmorganizer/printing"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:fo="http://www.w3.org/1999/XSL/Format"
    xmlns:exsl="http://exslt.org/common"
    xmlns:fn="http://www.w3.org/2005/xpath-functions">

  <!-- Get language from given parameter and load message translation file -->
  <!-- Using example: "$msg/id" -->
  <xsl:param name="lang"/>
  <xsl:variable name="msgcatalog" select="document('messages.xml')/messages"/>
  <xsl:variable name="msgbuilder">
    <xsl:for-each select="$msgcatalog/*">
      <xsl:element name="{name(.)}">
        <xsl:value-of select="tmsg[@lang=$lang]"/>
      </xsl:element>
    </xsl:for-each>
  </xsl:variable>
  <xsl:variable name="msg" select="exsl:node-set($msgbuilder)"/>

  <!-- ************************** -->
  <!-- Form local datetime string -->
  <xsl:template name="DateStr">

    <!-- Build variables -->
    <xsl:variable name="daynames" select="fn:tokenize($msg/Weekdays_short, ',')"/>
    <xsl:variable name="monthnames" select="fn:tokenize($msg/MonthsNames, ',')"/>
    <xsl:variable name="wdaynum" select="number(tmo:n_mweekdaynum)+1"/>
    <xsl:variable name="dttuple" select="fn:tokenize(tmo:n_mdt_iso, '-|T|:')"/>

    <xsl:variable name="wday" select="$daynames[$wdaynum]"/>
    <xsl:variable name="day" select="number($dttuple[3])"/>
    <xsl:variable name="month" select="$monthnames[number($dttuple[2])]"/>
    <xsl:variable name="year" select="number($dttuple[1])"/>

    <!-- Form date string -->
    <xsl:variable name="outdt" select="$msg/DateFormat"/>
    <xsl:variable name="outdt1" select="fn:replace(string($outdt), '\$B', string($wday))"/>
    <xsl:variable name="outdt2" select="fn:replace(string($outdt1), '\$D', string($day))"/>
    <xsl:variable name="outdt3" select="fn:replace(string($outdt2), '\$M', string($month))"/>
    <xsl:variable name="outdt4" select="fn:replace(string($outdt3), '\$Y', string($year))"/>
    <xsl:value-of select="$outdt4"/>

  </xsl:template>

</xsl:stylesheet>
