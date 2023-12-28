<?xml version="1.0" encoding="UTF-8"?>
<!-- *********************************************************************** -->
<!-- Collection of extended xslt functions usable in XSL-Templates -->
<!-- Usage: The current state loads the translation messages into scope -->
<!-- Author: Hanöfner Harald -->
<!-- *********************************************************************** -->

<xsl:stylesheet version="1.0"
    xmlns:tmo="http://4hy.de/tmorganizer/printing"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:fo="http://www.w3.org/1999/XSL/Format"
    xmlns:exsl="http://exslt.org/common"
    xmlns:str="http://exslt.org/strings"
    xmlns:dates="http://exslt.org/dates-and-times"
    xmlns:xalan="http://xml.apache.org/xalan"
    xmlns:javastr="xalan:java/java.lang.String">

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

</xsl:stylesheet>
